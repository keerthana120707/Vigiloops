import json
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy.orm import Session

from ..models import ActionHistory, ApprovalRequest, Incident, Runbook, User
from ..schemas import IncidentCreate
from .ai_service import analyze_incident_with_gemini
from .duplicate_service import find_duplicate_candidates
from .runbook_service import execute_predefined_runbook
from .verify_service import verify_incident_resolution


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def record_history(
    db: Session,
    incident_id: int,
    actor_name: str,
    action_type: str,
    message: str,
    actor_id: Optional[int] = None,
    details: Optional[dict] = None,
) -> ActionHistory:
    entry = ActionHistory(
        incident_id=incident_id,
        actor_id=actor_id,
        actor_name=actor_name,
        action_type=action_type,
        message=message,
        details_json=json.dumps(details) if details is not None else None,
    )
    db.add(entry)
    db.flush()
    return entry


def generate_ticket_key(db: Session) -> str:
    last_inc = db.query(Incident).order_by(Incident.id.desc()).first()
    next_num = (last_inc.id + 1001) if last_inc else 1001
    return f"VGL-{next_num}"


def process_new_incident(db: Session, payload: IncidentCreate, reporter: User) -> Incident:
    ticket_key = generate_ticket_key(db)
    incident = Incident(
        ticket_key=ticket_key,
        title=payload.title.strip(),
        description=payload.description.strip(),
        affected_system=payload.affected_system.strip() or "general",
        environment=payload.environment.strip() or "production",
        error_logs=payload.error_logs.strip() if payload.error_logs else None,
        reporter_id=reporter.id,
        status="open",
        verification_status="pending",
    )
    db.add(incident)
    db.flush()

    record_history(
        db,
        incident.id,
        actor_id=reporter.id,
        actor_name=reporter.full_name,
        action_type="created",
        message=f"Incident {ticket_key} submitted for '{incident.affected_system}' ({incident.environment}).",
    )

    # 1. Duplicate Detection
    candidates = find_duplicate_candidates(
        db,
        title=incident.title,
        description=incident.description,
        affected_system=incident.affected_system,
        exclude_incident_id=incident.id,
    )
    is_exact_duplicate = False
    if candidates:
        top_match, top_score = candidates[0]
        incident.duplicate_of_id = top_match.id
        incident.similarity_score = top_score
        if top_score >= 0.72:
            is_exact_duplicate = True
            record_history(
                db,
                incident.id,
                actor_name="Vigiloops Deduplicator",
                action_type="duplicate_detected",
                message=f"High-confidence duplicate of {top_match.ticket_key} (similarity {round(top_score * 100, 1)}%).",
                details={"duplicate_of_key": top_match.ticket_key, "score": top_score},
            )
        else:
            record_history(
                db,
                incident.id,
                actor_name="Vigiloops Deduplicator",
                action_type="duplicate_detected",
                message=f"Potential related ticket {top_match.ticket_key} (similarity {round(top_score * 100, 1)}%).",
                details={"candidate_key": top_match.ticket_key, "score": top_score},
            )

    # 2. Gemini AI / Fallback Triage
    triage = analyze_incident_with_gemini(
        title=incident.title,
        description=incident.description,
        affected_system=incident.affected_system,
        environment=incident.environment,
        error_logs=incident.error_logs,
    )
    incident.category = triage.category
    incident.priority = triage.priority
    incident.ai_summary = triage.summary
    incident.ai_reasoning = triage.reasoning
    incident.ai_confidence = triage.confidence
    incident.ai_status = triage.ai_status
    incident.triage_engine = triage.triage_engine
    incident.ai_error_detail = triage.ai_error_detail

    record_history(
        db,
        incident.id,
        actor_name="Vigiloops AI Triage",
        action_type="ai_triage",
        message=(
            f"Classified as {triage.category} | Priority {triage.priority} "
            f"(engine={triage.triage_engine}, ai_status={triage.ai_status}, confidence={triage.confidence})."
        ),
        details={
            "category": triage.category,
            "priority": triage.priority,
            "triage_engine": triage.triage_engine,
            "ai_status": triage.ai_status,
            "ai_error_detail": triage.ai_error_detail,
        },
    )

    # 3. Recommend Runbook
    runbook = db.query(Runbook).filter(Runbook.code == triage.recommended_runbook_code).first()
    if runbook:
        incident.recommended_runbook_id = runbook.id
        record_history(
            db,
            incident.id,
            actor_name="Vigiloops Runbook Engine",
            action_type="runbook_recommended",
            message=f"Recommended runbook {runbook.code}: {runbook.title} (risk={runbook.risk_level}).",
            details={"runbook_code": runbook.code, "requires_approval": runbook.requires_approval},
        )

    # 4. Automatic Status Assignment
    if is_exact_duplicate and incident.priority != "P1":
        incident.status = "duplicate"
        record_history(
            db,
            incident.id,
            actor_name="Vigiloops Workflow",
            action_type="status_changed",
            message=f"Automatically marked as 'duplicate' of {incident.duplicate_of.ticket_key}.",
        )
    else:
        incident.status = "triaged"
        record_history(
            db,
            incident.id,
            actor_name="Vigiloops Workflow",
            action_type="status_changed",
            message="Ticket status updated to 'triaged'.",
        )

    # 5. Optional Safe Auto-Remediation or P1 Critical Escalation
    if payload.auto_remediate_if_safe and runbook and not is_exact_duplicate:
        if runbook.requires_approval:
            req = ApprovalRequest(
                incident_id=incident.id,
                runbook_id=runbook.id,
                requested_by_id=reporter.id,
                status="pending",
                justification=f"Sensitive runbook {runbook.code} requires operator/admin approval before execution.",
            )
            db.add(req)
            incident.status = "awaiting_approval"
            record_history(
                db,
                incident.id,
                actor_id=reporter.id,
                actor_name=reporter.full_name,
                action_type="approval_requested",
                message=f"Sensitive runbook {runbook.code} queued for approval.",
            )
        else:
            exec_res = execute_predefined_runbook(db, runbook, incident)
            if exec_res["success"]:
                incident.status = "verifying"
                record_history(
                    db,
                    incident.id,
                    actor_name="Vigiloops Auto-Remediation",
                    action_type="remediation_executed",
                    message=f"Executed safe runbook {runbook.code}. Ticket moved to 'verifying' (requires verification before resolution).",
                    details={"logs": exec_res["logs"]},
                )
            else:
                incident.status = "escalated"
                incident.escalated_to = "Tier-2 On-Call SRE"
                incident.escalation_reason = exec_res["error"]
                incident.escalated_at = utcnow()
                record_history(
                    db,
                    incident.id,
                    actor_name="Vigiloops Auto-Remediation",
                    action_type="remediation_failed",
                    message=f"Safe runbook {runbook.code} failed: {exec_res['error']}",
                    details={"logs": exec_res["logs"]},
                )
                record_history(
                    db,
                    incident.id,
                    actor_name="Vigiloops Workflow",
                    action_type="escalated",
                    message=f"Auto-escalated to Tier-2 On-Call SRE: {exec_res['error']}",
                )
    elif incident.priority == "P1" and incident.status != "duplicate":
        incident.status = "escalated"
        incident.escalated_to = "Tier-2 On-Call SRE"
        incident.escalation_reason = "Automatic escalation: P1 Critical Incident requires immediate SRE response."
        incident.escalated_at = utcnow()
        record_history(
            db,
            incident.id,
            actor_name="Vigiloops Workflow",
            action_type="escalated",
            message="P1 Critical Incident automatically escalated to Tier-2 On-Call SRE.",
        )

    db.commit()
    db.refresh(incident)
    return incident


def request_or_execute_runbook(
    db: Session,
    incident: Incident,
    actor: User,
    runbook: Runbook,
    justification: str = "",
) -> dict:
    if runbook.requires_approval:
        existing_pending = (
            db.query(ApprovalRequest)
            .filter(
                ApprovalRequest.incident_id == incident.id,
                ApprovalRequest.runbook_id == runbook.id,
                ApprovalRequest.status == "pending",
            )
            .first()
        )
        if existing_pending:
            return {
                "executed": False,
                "requires_approval": True,
                "approval_request_id": existing_pending.id,
                "runbook_code": runbook.code,
                "status_after": incident.status,
                "step_logs": [],
                "message": f"Approval request #{existing_pending.id} is already pending for {runbook.code}.",
            }

        approval = ApprovalRequest(
            incident_id=incident.id,
            runbook_id=runbook.id,
            requested_by_id=actor.id,
            status="pending",
            justification=justification or f"Requested sensitive runbook {runbook.code} ({runbook.title}).",
        )
        db.add(approval)
        db.flush()
        incident.status = "awaiting_approval"
        incident.recommended_runbook_id = runbook.id
        record_history(
            db,
            incident.id,
            actor_id=actor.id,
            actor_name=actor.full_name,
            action_type="approval_requested",
            message=f"Sensitive runbook {runbook.code} requires approval (request #{approval.id}).",
        )
        db.commit()
        return {
            "executed": False,
            "requires_approval": True,
            "approval_request_id": approval.id,
            "runbook_code": runbook.code,
            "status_after": incident.status,
            "step_logs": [],
            "message": f"Approval required for sensitive runbook {runbook.code}. Request #{approval.id} created.",
        }

    # Safe runbook executes directly
    incident.recommended_runbook_id = runbook.id
    incident.status = "in_progress"
    exec_res = execute_predefined_runbook(db, runbook, incident)
    if exec_res["success"]:
        incident.status = "verifying"
        record_history(
            db,
            incident.id,
            actor_id=actor.id,
            actor_name=actor.full_name,
            action_type="remediation_executed",
            message=f"Executed safe runbook {runbook.code}. Awaiting mandatory verification before resolution.",
            details={"logs": exec_res["logs"]},
        )
        db.commit()
        return {
            "executed": True,
            "requires_approval": False,
            "approval_request_id": None,
            "runbook_code": runbook.code,
            "status_after": incident.status,
            "step_logs": exec_res["logs"],
            "message": f"Runbook {runbook.code} executed. Run verification to confirm resolution.",
        }
    else:
        incident.status = "escalated"
        incident.escalated_to = "Tier-2 On-Call SRE"
        incident.escalation_reason = exec_res["error"]
        incident.escalated_at = utcnow()
        record_history(
            db,
            incident.id,
            actor_id=actor.id,
            actor_name=actor.full_name,
            action_type="remediation_failed",
            message=f"Runbook {runbook.code} failed: {exec_res['error']}",
            details={"logs": exec_res["logs"]},
        )
        record_history(
            db,
            incident.id,
            actor_name="Vigiloops Workflow",
            action_type="escalated",
            message=f"Escalated due to failed remediation: {exec_res['error']}",
        )
        db.commit()
        return {
            "executed": False,
            "requires_approval": False,
            "approval_request_id": None,
            "runbook_code": runbook.code,
            "status_after": incident.status,
            "step_logs": exec_res["logs"],
            "message": exec_res["error"] or "Runbook execution failed.",
        }


def handle_approval_decision(
    db: Session,
    approval: ApprovalRequest,
    reviewer: User,
    decision: str,
    comment: str = "",
    execute_immediately: bool = True,
) -> ApprovalRequest:
    incident = approval.incident
    runbook = approval.runbook

    approval.reviewed_by_id = reviewer.id
    approval.review_comment = comment
    approval.reviewed_at = utcnow()

    if decision == "reject":
        approval.status = "rejected"
        incident.status = "escalated"
        incident.escalated_to = "Tier-2 Security & Infrastructure Lead"
        incident.escalation_reason = f"Sensitive runbook {runbook.code} was rejected by {reviewer.full_name}: {comment or 'No reason provided'}"
        incident.escalated_at = utcnow()
        record_history(
            db,
            incident.id,
            actor_id=reviewer.id,
            actor_name=reviewer.full_name,
            action_type="approval_rejected",
            message=f"Rejected approval #{approval.id} for {runbook.code}. {comment}".strip(),
        )
        record_history(
            db,
            incident.id,
            actor_name="Vigiloops Workflow",
            action_type="escalated",
            message=f"Escalated after approval rejection: {incident.escalation_reason}",
        )
        db.commit()
        db.refresh(approval)
        return approval

    # Approved
    approval.status = "approved"
    record_history(
        db,
        incident.id,
        actor_id=reviewer.id,
        actor_name=reviewer.full_name,
        action_type="approval_granted",
        message=f"Approved sensitive runbook {runbook.code} (request #{approval.id}). {comment}".strip(),
    )

    if execute_immediately:
        exec_res = execute_predefined_runbook(db, runbook, incident)
        if exec_res["success"]:
            approval.status = "executed"
            incident.status = "verifying"
            record_history(
                db,
                incident.id,
                actor_id=reviewer.id,
                actor_name=reviewer.full_name,
                action_type="remediation_executed",
                message=f"Executed approved runbook {runbook.code}. Ticket moved to 'verifying'.",
                details={"logs": exec_res["logs"]},
            )
        else:
            incident.status = "escalated"
            incident.escalated_to = "Tier-2 On-Call SRE"
            incident.escalation_reason = exec_res["error"]
            incident.escalated_at = utcnow()
            record_history(
                db,
                incident.id,
                actor_id=reviewer.id,
                actor_name=reviewer.full_name,
                action_type="remediation_failed",
                message=f"Approved runbook {runbook.code} failed: {exec_res['error']}",
                details={"logs": exec_res["logs"]},
            )
            record_history(
                db,
                incident.id,
                actor_name="Vigiloops Workflow",
                action_type="escalated",
                message=f"Escalated after failed remediation: {exec_res['error']}",
            )
    else:
        incident.status = "in_progress"

    db.commit()
    db.refresh(approval)
    return approval


def run_verification_and_update(
    db: Session,
    incident: Incident,
    actor: User,
    operator_confirmed: bool = False,
    notes: str = "",
) -> dict:
    result = verify_incident_resolution(
        db,
        incident,
        operator_confirmed=operator_confirmed,
        notes=notes,
    )

    if result["passed"]:
        incident.verification_status = "passed"
        incident.verification_notes = result["message"]
        incident.status = "resolved"
        incident.resolved_at = utcnow()
        record_history(
            db,
            incident.id,
            actor_id=actor.id,
            actor_name=actor.full_name,
            action_type="verification_passed",
            message=result["message"],
            details={"checks": result["checks"]},
        )
        record_history(
            db,
            incident.id,
            actor_name="Vigiloops Workflow",
            action_type="status_changed",
            message="Incident verified and automatically marked as 'resolved'.",
        )
    else:
        incident.verification_status = "failed"
        incident.verification_notes = result["message"]
        incident.status = "escalated"
        incident.escalated_to = "Tier-2 On-Call SRE"
        incident.escalation_reason = f"Verification failed: {result['message']}"
        incident.escalated_at = utcnow()
        record_history(
            db,
            incident.id,
            actor_id=actor.id,
            actor_name=actor.full_name,
            action_type="verification_failed",
            message=result["message"],
            details={"checks": result["checks"]},
        )
        record_history(
            db,
            incident.id,
            actor_name="Vigiloops Workflow",
            action_type="escalated",
            message=f"Verification failed; automatically escalated to Tier-2 On-Call SRE.",
        )

    db.commit()
    db.refresh(incident)
    return {
        "passed": result["passed"],
        "status_after": incident.status,
        "checks": result["checks"],
        "message": result["message"],
    }


def escalate_incident(
    db: Session,
    incident: Incident,
    actor: User,
    escalated_to: str,
    reason: str,
) -> Incident:
    incident.status = "escalated"
    incident.escalated_to = escalated_to
    incident.escalation_reason = reason
    incident.escalated_at = utcnow()
    record_history(
        db,
        incident.id,
        actor_id=actor.id,
        actor_name=actor.full_name,
        action_type="escalated",
        message=f"Manually escalated to {escalated_to}: {reason}",
    )
    db.commit()
    db.refresh(incident)
    return incident
