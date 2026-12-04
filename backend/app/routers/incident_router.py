import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..database import get_db
from ..models import Incident, Runbook, User
from ..schemas import (
    ActionHistoryOut,
    ApprovalRequestOut,
    DuplicateCandidateOut,
    EscalateIncidentRequest,
    ExecuteRunbookRequest,
    IncidentCreate,
    IncidentDetailOut,
    IncidentOut,
    RunbookExecutionResult,
    RunbookOut,
    VerificationResult,
    VerifyIncidentRequest,
)
from ..services.ai_service import analyze_incident_with_gemini
from ..services.duplicate_service import find_duplicate_candidates
from ..services.workflow_service import (
    escalate_incident,
    process_new_incident,
    record_history,
    request_or_execute_runbook,
    run_verification_and_update,
)

router = APIRouter(prefix="/api/incidents", tags=["Incidents"])


def _serialize_runbook(rb: Optional[Runbook]) -> Optional[RunbookOut]:
    if not rb:
        return None
    return RunbookOut(
        id=rb.id,
        code=rb.code,
        title=rb.title,
        category=rb.category,
        description=rb.description,
        risk_level=rb.risk_level,
        requires_approval=rb.requires_approval,
        target_service=rb.target_service,
        estimated_duration_sec=rb.estimated_duration_sec,
        steps=json.loads(rb.steps_json) if rb.steps_json else [],
        verification_rule=rb.verification_rule,
    )


def _to_incident_out(inc: Incident) -> IncidentOut:
    return IncidentOut(
        id=inc.id,
        ticket_key=inc.ticket_key,
        title=inc.title,
        description=inc.description,
        affected_system=inc.affected_system,
        environment=inc.environment,
        error_logs=inc.error_logs,
        reporter_id=inc.reporter_id,
        reporter_name=inc.reporter.full_name if inc.reporter else None,
        assigned_to=inc.assigned_to,
        category=inc.category,
        priority=inc.priority,
        status=inc.status,
        ai_status=inc.ai_status,
        triage_engine=inc.triage_engine,
        ai_summary=inc.ai_summary,
        ai_reasoning=inc.ai_reasoning,
        ai_confidence=inc.ai_confidence,
        ai_error_detail=inc.ai_error_detail,
        duplicate_of_id=inc.duplicate_of_id,
        duplicate_of_key=inc.duplicate_of.ticket_key if inc.duplicate_of else None,
        similarity_score=inc.similarity_score,
        recommended_runbook_id=inc.recommended_runbook_id,
        recommended_runbook=_serialize_runbook(inc.recommended_runbook),
        verification_status=inc.verification_status,
        verification_notes=inc.verification_notes,
        escalated_to=inc.escalated_to,
        escalation_reason=inc.escalation_reason,
        escalated_at=inc.escalated_at,
        created_at=inc.created_at,
        updated_at=inc.updated_at,
        resolved_at=inc.resolved_at,
    )


@router.get("", response_model=List[IncidentOut])
def list_incidents(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(Incident)
    if status_filter:
        q = q.filter(Incident.status == status_filter)
    if priority:
        q = q.filter(Incident.priority == priority.upper())
    if category:
        q = q.filter(Incident.category == category)
    if search:
        term = f"%{search.strip()}%"
        q = q.filter(
            or_(
                Incident.ticket_key.ilike(term),
                Incident.title.ilike(term),
                Incident.description.ilike(term),
                Incident.affected_system.ilike(term),
            )
        )
    items = q.order_by(Incident.created_at.desc()).all()
    return [_to_incident_out(i) for i in items]


@router.post("", response_model=IncidentDetailOut, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    incident = process_new_incident(db, payload, current_user)
    return get_incident(incident.id, db=db, _=current_user)


@router.get("/{incident_id}", response_model=IncidentDetailOut)
def get_incident(
    incident_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    candidates = find_duplicate_candidates(
        db,
        title=inc.title,
        description=inc.description,
        affected_system=inc.affected_system,
        exclude_incident_id=inc.id,
        candidate_threshold=0.40,
        limit=4,
    )
    cand_out = [
        DuplicateCandidateOut(
            incident_id=match.id,
            ticket_key=match.ticket_key,
            title=match.title,
            status=match.status,
            priority=match.priority,
            similarity_score=score,
        )
        for match, score in candidates
    ]

    approvals_out = [
        ApprovalRequestOut(
            id=ap.id,
            incident_id=ap.incident_id,
            runbook_id=ap.runbook_id,
            runbook_code=ap.runbook.code if ap.runbook else None,
            runbook_title=ap.runbook.title if ap.runbook else None,
            incident_ticket_key=inc.ticket_key,
            incident_title=inc.title,
            requested_by_id=ap.requested_by_id,
            requested_by_name=ap.requested_by.full_name if ap.requested_by else None,
            status=ap.status,
            justification=ap.justification,
            reviewed_by_id=ap.reviewed_by_id,
            reviewed_by_name=ap.reviewed_by.full_name if ap.reviewed_by else None,
            review_comment=ap.review_comment,
            reviewed_at=ap.reviewed_at,
            created_at=ap.created_at,
        )
        for ap in inc.approvals
    ]

    base = _to_incident_out(inc)
    return IncidentDetailOut(
        **base.model_dump(),
        history=[ActionHistoryOut.model_validate(h) for h in inc.history],
        approvals=approvals_out,
        duplicate_candidates=cand_out,
    )


@router.post("/{incident_id}/execute-runbook", response_model=RunbookExecutionResult)
def execute_runbook_endpoint(
    incident_id: int,
    payload: ExecuteRunbookRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    if inc.status == "resolved":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Incident is already resolved.")

    rb_id = payload.runbook_id or inc.recommended_runbook_id
    if not rb_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No runbook specified or recommended.")

    runbook = db.query(Runbook).filter(Runbook.id == rb_id).first()
    if not runbook:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Runbook not found.")

    res = request_or_execute_runbook(
        db=db,
        incident=inc,
        actor=current_user,
        runbook=runbook,
        justification=payload.justification or "",
    )
    return RunbookExecutionResult(**res)


@router.post("/{incident_id}/verify", response_model=VerificationResult)
def verify_incident_endpoint(
    incident_id: int,
    payload: VerifyIncidentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    if inc.status == "resolved":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Incident is already verified and resolved.")

    res = run_verification_and_update(
        db=db,
        incident=inc,
        actor=current_user,
        operator_confirmed=payload.operator_confirmed,
        notes=payload.notes or "",
    )
    return VerificationResult(**res)


@router.post("/{incident_id}/escalate", response_model=IncidentOut)
def escalate_incident_endpoint(
    incident_id: int,
    payload: EscalateIncidentRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")
    if inc.status == "resolved":
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Cannot escalate a resolved incident.")

    updated = escalate_incident(
        db=db,
        incident=inc,
        actor=current_user,
        escalated_to=payload.escalated_to,
        reason=payload.reason,
    )
    return _to_incident_out(updated)


@router.post("/{incident_id}/retriage", response_model=IncidentDetailOut)
def retriage_incident_endpoint(
    incident_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    inc = db.query(Incident).filter(Incident.id == incident_id).first()
    if not inc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Incident not found.")

    triage = analyze_incident_with_gemini(
        title=inc.title,
        description=inc.description,
        affected_system=inc.affected_system,
        environment=inc.environment,
        error_logs=inc.error_logs,
    )
    inc.category = triage.category
    inc.priority = triage.priority
    inc.ai_summary = triage.summary
    inc.ai_reasoning = triage.reasoning
    inc.ai_confidence = triage.confidence
    inc.ai_status = triage.ai_status
    inc.triage_engine = triage.triage_engine
    inc.ai_error_detail = triage.ai_error_detail

    rb = db.query(Runbook).filter(Runbook.code == triage.recommended_runbook_code).first()
    if rb:
        inc.recommended_runbook_id = rb.id

    record_history(
        db,
        inc.id,
        actor_id=current_user.id,
        actor_name=current_user.full_name,
        action_type="ai_triage",
        message=f"Re-triaged: {triage.category} | {triage.priority} (engine={triage.triage_engine}, ai_status={triage.ai_status}).",
    )
    db.commit()
    return get_incident(inc.id, db=db, _=current_user)
