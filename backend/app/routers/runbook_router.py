import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import get_current_user, require_roles
from ..database import get_db
from ..models import ApprovalRequest, ManagedService, Runbook, User
from ..schemas import ApprovalDecisionRequest, ApprovalRequestOut, ManagedServiceOut, RunbookOut
from ..services.workflow_service import handle_approval_decision

router = APIRouter(prefix="/api/runbooks", tags=["Runbooks & Approvals"])


def _to_runbook_out(rb: Runbook) -> RunbookOut:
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


def _to_approval_out(ap: ApprovalRequest) -> ApprovalRequestOut:
    return ApprovalRequestOut(
        id=ap.id,
        incident_id=ap.incident_id,
        runbook_id=ap.runbook_id,
        runbook_code=ap.runbook.code if ap.runbook else None,
        runbook_title=ap.runbook.title if ap.runbook else None,
        incident_ticket_key=ap.incident.ticket_key if ap.incident else None,
        incident_title=ap.incident.title if ap.incident else None,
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


@router.get("", response_model=List[RunbookOut])
def list_runbooks(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    items = db.query(Runbook).order_by(Runbook.code.asc()).all()
    return [_to_runbook_out(rb) for rb in items]


@router.get("/services", response_model=List[ManagedServiceOut])
def list_services(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    return db.query(ManagedService).order_by(ManagedService.name.asc()).all()


@router.get("/approvals", response_model=List[ApprovalRequestOut])
def list_approvals(
    status_filter: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    q = db.query(ApprovalRequest).order_by(ApprovalRequest.created_at.desc())
    if status_filter:
        q = q.filter(ApprovalRequest.status == status_filter)
    return [_to_approval_out(ap) for ap in q.all()]


@router.post("/approvals/{approval_id}/decide", response_model=ApprovalRequestOut)
def decide_approval(
    approval_id: int,
    payload: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    reviewer: User = Depends(require_roles("admin", "operator")),
):
    ap = db.query(ApprovalRequest).filter(ApprovalRequest.id == approval_id).first()
    if not ap:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Approval request not found.")
    if ap.status != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Approval request #{approval_id} has already been {ap.status}.",
        )
    updated = handle_approval_decision(
        db=db,
        approval=ap,
        reviewer=reviewer,
        decision=payload.decision,
        comment=payload.comment or "",
        execute_immediately=payload.execute_immediately,
    )
    return _to_approval_out(updated)
