import csv
import io
import json
from collections import Counter
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session

from ..auth import get_current_user
from ..config import settings
from ..database import get_db
from ..models import ActionHistory, Incident, User
from ..schemas import AnalyticsSummaryOut

router = APIRouter(prefix="/api/analytics", tags=["Analytics & Reports"])


@router.get("/summary", response_model=AnalyticsSummaryOut)
def get_analytics_summary(
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    incidents = db.query(Incident).all()
    total = len(incidents)

    status_counts = Counter(i.status for i in incidents)
    priority_counts = Counter(i.priority for i in incidents)
    category_counts = Counter(i.category for i in incidents)

    resolved_items = [i for i in incidents if i.status == "resolved" and i.resolved_at and i.created_at]
    avg_res_min = None
    if resolved_items:
        durations = []
        for i in resolved_items:
            c = i.created_at
            r = i.resolved_at
            if c.tzinfo is None and r.tzinfo is not None:
                r = r.replace(tzinfo=None)
            elif c.tzinfo is not None and r.tzinfo is None:
                c = c.replace(tzinfo=None)
            durations.append(max(0.0, (r - c).total_seconds() / 60.0))
        avg_res_min = round(sum(durations) / len(durations), 1)

    resolved_count = status_counts.get("resolved", 0)
    escalated_count = status_counts.get("escalated", 0)

    resolution_rate = round((resolved_count / total) * 100, 1) if total > 0 else 0.0
    escalation_rate = round((escalated_count / total) * 100, 1) if total > 0 else 0.0

    gemini_count = sum(1 for i in incidents if i.triage_engine == "gemini")
    fallback_count = sum(1 for i in incidents if i.triage_engine == "rule_based_fallback")

    recent_events = (
        db.query(ActionHistory)
        .order_by(ActionHistory.created_at.desc())
        .limit(12)
        .all()
    )
    timeline = [
        {
            "id": ev.id,
            "incident_id": ev.incident_id,
            "ticket_key": ev.incident.ticket_key if ev.incident else None,
            "actor_name": ev.actor_name,
            "action_type": ev.action_type,
            "message": ev.message,
            "created_at": ev.created_at.isoformat(),
        }
        for ev in recent_events
    ]

    return AnalyticsSummaryOut(
        total_incidents=total,
        open_incidents=status_counts.get("open", 0) + status_counts.get("triaged", 0),
        in_progress_incidents=status_counts.get("in_progress", 0),
        awaiting_approval_incidents=status_counts.get("awaiting_approval", 0),
        verifying_incidents=status_counts.get("verifying", 0),
        resolved_incidents=resolved_count,
        escalated_incidents=escalated_count,
        duplicate_incidents=status_counts.get("duplicate", 0),
        resolution_rate_pct=resolution_rate,
        escalation_rate_pct=escalation_rate,
        avg_resolution_minutes=avg_res_min,
        gemini_triaged_count=gemini_count,
        fallback_triaged_count=fallback_count,
        ai_configured=bool((settings.gemini_api_key or "").strip()),
        by_priority={p: priority_counts.get(p, 0) for p in ["P1", "P2", "P3", "P4"]},
        by_category=dict(category_counts),
        by_status=dict(status_counts),
        recent_timeline=timeline,
    )


@router.get("/export")
def export_report(
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    incidents = db.query(Incident).order_by(Incident.created_at.desc()).all()

    rows = [
        {
            "ticket_key": i.ticket_key,
            "title": i.title,
            "affected_system": i.affected_system,
            "environment": i.environment,
            "category": i.category,
            "priority": i.priority,
            "status": i.status,
            "triage_engine": i.triage_engine,
            "ai_status": i.ai_status,
            "verification_status": i.verification_status,
            "escalated_to": i.escalated_to or "",
            "created_at": i.created_at.isoformat(),
            "resolved_at": i.resolved_at.isoformat() if i.resolved_at else "",
        }
        for i in incidents
    ]

    if format == "json":
        return Response(
            content=json.dumps({"incidents": rows, "count": len(rows)}, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=vigiloops_incident_report.json"},
        )

    output = io.StringIO()
    fieldnames = [
        "ticket_key", "title", "affected_system", "environment", "category",
        "priority", "status", "triage_engine", "ai_status", "verification_status",
        "escalated_to", "created_at", "resolved_at",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)

    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=vigiloops_incident_report.csv"},
    )
