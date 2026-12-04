from pathlib import Path
from typing import Any, Dict, List

import psutil
from sqlalchemy.orm import Session

from ..config import settings
from ..models import ActionHistory, Incident, ManagedService, Runbook


def verify_incident_resolution(
    db: Session,
    incident: Incident,
    operator_confirmed: bool = False,
    notes: str = "",
) -> Dict[str, Any]:
    """
    Performs mandatory post-remediation checks before an incident can be marked resolved.
    Never marks an incident resolved if remediation hasn't run or health checks fail.
    """
    checks: List[Dict[str, Any]] = []

    # Check 1: Ensure remediation actually ran
    remediation_ran = (
        db.query(ActionHistory)
        .filter(
            ActionHistory.incident_id == incident.id,
            ActionHistory.action_type == "remediation_executed",
        )
        .first()
    )
    checks.append({
        "name": "remediation_executed_check",
        "passed": remediation_ran is not None,
        "detail": "Predefined runbook execution recorded." if remediation_ran else "No successful remediation runbook execution recorded yet.",
    })

    # Check 2: Simulated failure flag in logs (for testing / fault injection honesty)
    if "SIMULATE_VERIFY_FAIL" in (incident.error_logs or "").upper():
        checks.append({
            "name": "post_remediation_probe",
            "passed": False,
            "detail": "Post-remediation probe detected persistent fault (SIMULATE_VERIFY_FAIL).",
        })

    # Check 3: Verify target ManagedService health if runbook has one
    runbook: Runbook | None = incident.recommended_runbook
    if runbook and runbook.target_service:
        svc = db.query(ManagedService).filter(ManagedService.name == runbook.target_service).first()
        if svc:
            svc_healthy = svc.status == "healthy" and svc.error_rate < 2.0 and svc.latency_ms < 250.0
            checks.append({
                "name": f"service_health:{svc.name}",
                "passed": svc_healthy,
                "detail": (
                    f"status={svc.status}, latency={svc.latency_ms}ms, error_rate={svc.error_rate}%"
                ),
            })

        # Check 4: Verify runtime artifact created by safe remediation
        if runbook.code == "RB-NET-01":
            exists = (settings.runtime_cache_dir / "dns_cache.json").exists()
            checks.append({"name": "dns_cache_artifact", "passed": exists, "detail": "DNS cache reset file verified." if exists else "DNS cache reset file missing."})
        elif runbook.code == "RB-AUTH-01":
            exists = (settings.runtime_cache_dir / "sso_tokens.json").exists()
            checks.append({"name": "sso_cache_artifact", "passed": exists, "detail": "SSO cache refresh file verified." if exists else "SSO cache refresh file missing."})
        elif runbook.code == "RB-DB-01":
            exists = (settings.runtime_cache_dir / "db_pool_state.json").exists()
            checks.append({"name": "db_pool_artifact", "passed": exists, "detail": "DB pool recycle state verified." if exists else "DB pool recycle state missing."})
        elif runbook.code == "RB-INFRA-01":
            disk = psutil.disk_usage(str(Path(settings.runtime_logs_dir).anchor or "."))
            ok = disk.percent < 98.0
            checks.append({"name": "disk_headroom_check", "passed": ok, "detail": f"Disk usage at {disk.percent}% (threshold < 98%)."})
        elif runbook.code == "RB-HW-01":
            checks.append({
                "name": "endpoint_operator_confirmation",
                "passed": operator_confirmed,
                "detail": "Operator confirmed user endpoint recovery." if operator_confirmed else "Hardware/endpoint runbook requires operator confirmation checkbox.",
            })

    all_passed = len(checks) > 0 and all(c["passed"] for c in checks)
    summary_msg = (
        "All post-remediation verification checks passed."
        if all_passed
        else "One or more verification checks failed; incident cannot be marked resolved."
    )
    if notes:
        summary_msg = f"{summary_msg} Notes: {notes}"

    return {
        "passed": all_passed,
        "checks": checks,
        "message": summary_msg,
    }
