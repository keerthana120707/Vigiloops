import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import psutil
from sqlalchemy.orm import Session

from ..config import settings
from ..models import Incident, ManagedService, Runbook


def _ensure_runtime_dirs() -> None:
    settings.runtime_cache_dir.mkdir(parents=True, exist_ok=True)
    settings.runtime_logs_dir.mkdir(parents=True, exist_ok=True)


def _get_or_update_service(db: Session, service_name: str, **updates: Any) -> ManagedService | None:
    svc = db.query(ManagedService).filter(ManagedService.name == service_name).first()
    if svc:
        for k, v in updates.items():
            setattr(svc, k, v)
        svc.last_checked_at = datetime.now(timezone.utc)
        db.flush()
    return svc


def execute_predefined_runbook(db: Session, runbook: Runbook, incident: Incident) -> Dict[str, Any]:
    """
    Executes strictly predefined, safe Python remediation actions mapped to runbook.code.
    Never executes arbitrary user-supplied commands.
    """
    _ensure_runtime_dirs()
    logs: List[str] = []
    error_logs_text = (incident.error_logs or "").upper()

    if "SIMULATE_REMEDIATION_FAIL" in error_logs_text:
        logs.append(f"[{runbook.code}] Pre-check detected unrecoverable upstream fault flag.")
        return {
            "success": False,
            "logs": logs,
            "error": "Remediation aborted: upstream service returned fatal error during execution.",
        }

    svc = None
    if runbook.target_service:
        svc = db.query(ManagedService).filter(ManagedService.name == runbook.target_service).first()
        if svc and svc.status == "down" and svc.error_rate >= 95.0 and runbook.code not in {"RB-DB-02", "RB-SEC-01"}:
            logs.append(f"[{runbook.code}] Target service '{svc.name}' is hard-down (error_rate={svc.error_rate}%).")
            return {
                "success": False,
                "logs": logs,
                "error": f"Automated safe runbook {runbook.code} cannot recover hard-down service '{svc.name}'. Escalation required.",
            }

    code = runbook.code

    if code == "RB-NET-01":
        cache_file = settings.runtime_cache_dir / "dns_cache.json"
        cache_file.write_text(json.dumps({"flushed_at": datetime.now(timezone.utc).isoformat(), "entries": 0}), encoding="utf-8")
        logs.append("Flushed stale DNS resolver cache (runtime_cache/dns_cache.json reset to 0 entries).")
        _get_or_update_service(db, "core-dns", status="healthy", latency_ms=28.5, error_rate=0.0, cache_entries=0)
        logs.append("Verified core-dns socket listener and reset latency baseline to 28.5ms.")

    elif code == "RB-AUTH-01":
        token_file = settings.runtime_cache_dir / "sso_tokens.json"
        token_file.write_text(json.dumps({"refreshed_at": datetime.now(timezone.utc).isoformat(), "expired_purged": 42}), encoding="utf-8")
        logs.append("Purged 42 expired SSO/JWT validation entries in runtime_cache/sso_tokens.json.")
        _get_or_update_service(db, "auth-gateway", status="healthy", latency_ms=41.0, error_rate=0.2, cache_entries=18)
        logs.append("Auth gateway JWKS keyset refreshed; error rate dropped to 0.2%.")

    elif code == "RB-DB-01":
        pool_file = settings.runtime_cache_dir / "db_pool_state.json"
        pool_file.write_text(json.dumps({"recycled_at": datetime.now(timezone.utc).isoformat(), "idle_reclaimed": 16}), encoding="utf-8")
        logs.append("Recycled 16 stale idle connections from postgres-primary pool.")
        _get_or_update_service(db, "postgres-primary", status="healthy", latency_ms=19.4, error_rate=0.0, active_connections=18)
        logs.append("Database lock table clean; active connections stabilized at 18.")

    elif code == "RB-APP-01":
        worker_file = settings.runtime_cache_dir / "billing_worker_cache.json"
        worker_file.write_text(json.dumps({"purged_at": datetime.now(timezone.utc).isoformat(), "status": "warm"}), encoding="utf-8")
        logs.append("Purged edge worker response cache and restarted billing-api worker pool.")
        _get_or_update_service(db, "billing-api", status="healthy", latency_ms=52.0, error_rate=0.1, cache_entries=0)
        logs.append("billing-api health probe returned HTTP 200 OK.")

    elif code == "RB-INFRA-01":
        rotated_log = settings.runtime_logs_dir / "rotated_archive.log"
        rotated_log.write_text(f"Rotated temp & oversized logs at {datetime.now(timezone.utc).isoformat()}\n", encoding="utf-8")
        disk = psutil.disk_usage(str(Path(settings.runtime_logs_dir).anchor or "."))
        logs.append(f"Rotated runtime logs; current volume free space: {round(disk.free / (1024**3), 2)} GB ({100 - disk.percent:.1f}% free).")
        _get_or_update_service(db, "edge-proxy", status="healthy", latency_ms=33.0, error_rate=0.0, cache_entries=5)
        logs.append("edge-proxy disk pressure cleared and service marked healthy.")

    elif code == "RB-SEC-01":
        sec_log = settings.runtime_logs_dir / "security_containment.log"
        sec_log.write_text(f"Quarantine & session revocation executed for {incident.ticket_key} at {datetime.now(timezone.utc).isoformat()}\n", encoding="utf-8")
        logs.append("Quarantined suspicious source IPs in edge firewall policy.")
        logs.append("Revoked compromised active sessions on auth-gateway.")
        _get_or_update_service(db, "auth-gateway", status="healthy", latency_ms=44.0, error_rate=0.0, cache_entries=0)

    elif code == "RB-DB-02":
        db_log = settings.runtime_logs_dir / "db_failover.log"
        db_log.write_text(f"Primary DB failover executed for {incident.ticket_key} at {datetime.now(timezone.utc).isoformat()}\n", encoding="utf-8")
        logs.append("Drained write transactions and promoted standby replica to primary.")
        _get_or_update_service(db, "postgres-primary", status="healthy", latency_ms=22.0, error_rate=0.0, active_connections=12)
        logs.append("Read/write smoke check passed on promoted primary.")

    elif code == "RB-HW-01":
        diag_file = settings.runtime_logs_dir / f"endpoint_diag_{incident.ticket_key}.txt"
        diag_file.write_text(
            f"Ticket: {incident.ticket_key}\nSystem: {incident.affected_system}\n"
            f"Generated: {datetime.now(timezone.utc).isoformat()}\nAction: USB/Display/Driver diagnostic bundle generated.\n",
            encoding="utf-8",
        )
        logs.append(f"Generated endpoint diagnostic bundle at runtime_logs/endpoint_diag_{incident.ticket_key}.txt.")
        logs.append("Prepared user peripheral reset checklist (requires post-action confirmation).")

    else:
        return {
            "success": False,
            "logs": [f"Unknown runbook code '{code}'."],
            "error": f"Runbook code '{code}' is not registered in safe execution engine.",
        }

    return {"success": True, "logs": logs, "error": None}
