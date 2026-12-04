import json
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from .auth import hash_password
from .models import ActionHistory, ApprovalRequest, Incident, ManagedService, Runbook, User


def seed_database(db: Session) -> None:
    # 1. Seed Users
    if db.query(User).count() == 0:
        users = [
            User(
                email="admin@vigiloops.io",
                username="admin",
                full_name="Alex Morgan",
                role="admin",
                department="Site Reliability Engineering",
                password_hash=hash_password("Admin@123"),
            ),
            User(
                email="sre@vigiloops.io",
                username="operator",
                full_name="Priya Nair",
                role="operator",
                department="Platform Operations",
                password_hash=hash_password("Operator@123"),
            ),
            User(
                email="user@vigiloops.io",
                username="reporter",
                full_name="Jordan Lee",
                role="reporter",
                department="Product Engineering",
                password_hash=hash_password("Reporter@123"),
            ),
        ]
        db.add_all(users)
        db.flush()

    # 2. Seed Managed Services
    if db.query(ManagedService).count() == 0:
        services = [
            ManagedService(
                name="core-dns",
                display_name="Core DNS Resolver",
                category="Network & Connectivity",
                status="degraded",
                latency_ms=340.0,
                error_rate=4.5,
                cache_entries=980,
                active_connections=64,
            ),
            ManagedService(
                name="auth-gateway",
                display_name="SSO & Auth Gateway",
                category="Authentication & Access",
                status="degraded",
                latency_ms=285.0,
                error_rate=3.8,
                cache_entries=412,
                active_connections=120,
            ),
            ManagedService(
                name="postgres-primary",
                display_name="PostgreSQL Primary Cluster",
                category="Database & Storage",
                status="healthy",
                latency_ms=24.0,
                error_rate=0.0,
                cache_entries=0,
                active_connections=34,
            ),
            ManagedService(
                name="billing-api",
                display_name="Billing & Checkout API",
                category="Application & API",
                status="healthy",
                latency_ms=48.0,
                error_rate=0.1,
                cache_entries=15,
                active_connections=42,
            ),
            ManagedService(
                name="edge-proxy",
                display_name="Edge Ingress Proxy",
                category="Infrastructure & Compute",
                status="healthy",
                latency_ms=31.0,
                error_rate=0.0,
                cache_entries=12,
                active_connections=88,
            ),
        ]
        db.add_all(services)
        db.flush()

    # 3. Seed Runbooks
    if db.query(Runbook).count() == 0:
        runbooks = [
            Runbook(
                code="RB-NET-01",
                title="DNS Resolver Cache Flush & Socket Probe",
                category="Network & Connectivity",
                description="Safely flushes stale DNS cache entries and probes core-dns listener latency.",
                risk_level="safe",
                requires_approval=False,
                target_service="core-dns",
                estimated_duration_sec=10,
                steps_json=json.dumps([
                    "Flush stale DNS resolver cache entries",
                    "Verify UDP/TCP port 53 socket listener",
                    "Confirm latency returns below 100ms",
                ]),
                verification_rule="dns_health_and_cache_cleared",
            ),
            Runbook(
                code="RB-AUTH-01",
                title="SSO Token Cache Refresh & Gateway Probe",
                category="Authentication & Access",
                description="Purges expired JWT/SSO validation cache and refreshes JWKS keys on auth-gateway.",
                risk_level="safe",
                requires_approval=False,
                target_service="auth-gateway",
                estimated_duration_sec=12,
                steps_json=json.dumps([
                    "Purge expired token validation cache",
                    "Refresh upstream OIDC/JWKS keyset",
                    "Probe auth-gateway /health endpoint",
                ]),
                verification_rule="auth_gateway_healthy",
            ),
            Runbook(
                code="RB-DB-01",
                title="Idle Connection Pool Recycle & Lock Check",
                category="Database & Storage",
                description="Reclaims stale idle database connections without dropping active transactions.",
                risk_level="safe",
                requires_approval=False,
                target_service="postgres-primary",
                estimated_duration_sec=15,
                steps_json=json.dumps([
                    "Inspect pg_stat_activity for idle-in-transaction connections",
                    "Recycle stale idle pool slots",
                    "Confirm active connection count below threshold",
                ]),
                verification_rule="postgres_pool_healthy",
            ),
            Runbook(
                code="RB-DB-02",
                title="Primary Database Failover & Connection Drain",
                category="Database & Storage",
                description="SENSITIVE: Drains write traffic and promotes standby replica to primary.",
                risk_level="sensitive",
                requires_approval=True,
                target_service="postgres-primary",
                estimated_duration_sec=60,
                steps_json=json.dumps([
                    "Validate standby replica replication lag < 50ms",
                    "Drain active write transactions gracefully",
                    "Promote standby replica and update service DNS",
                ]),
                verification_rule="postgres_failover_healthy",
            ),
            Runbook(
                code="RB-APP-01",
                title="Edge Worker Cache Purge & Health Probe",
                category="Application & API",
                description="Clears stale worker cache and performs rolling worker pool refresh on billing-api.",
                risk_level="safe",
                requires_approval=False,
                target_service="billing-api",
                estimated_duration_sec=15,
                steps_json=json.dumps([
                    "Purge stale edge worker response cache",
                    "Gracefully cycle application worker pool",
                    "Verify HTTP 200 on health check",
                ]),
                verification_rule="billing_api_healthy",
            ),
            Runbook(
                code="RB-INFRA-01",
                title="Temp & Log Rotation Cleanup",
                category="Infrastructure & Compute",
                description="Rotates oversized runtime logs and reclaims temporary disk cache on edge-proxy.",
                risk_level="safe",
                requires_approval=False,
                target_service="edge-proxy",
                estimated_duration_sec=12,
                steps_json=json.dumps([
                    "Rotate runtime log archives",
                    "Verify free volume disk headroom",
                    "Confirm edge-proxy health check",
                ]),
                verification_rule="disk_headroom_and_proxy_healthy",
            ),
            Runbook(
                code="RB-SEC-01",
                title="Suspicious IP Quarantine & Global Session Revocation",
                category="Security & Compliance",
                description="SENSITIVE: Blocks offending IPs at edge firewall and revokes active auth sessions.",
                risk_level="sensitive",
                requires_approval=True,
                target_service="auth-gateway",
                estimated_duration_sec=25,
                steps_json=json.dumps([
                    "Push offending IP ranges to edge firewall deny-list",
                    "Revoke active session tokens across auth-gateway",
                    "Verify zero unauthorized login spikes",
                ]),
                verification_rule="security_containment_verified",
            ),
            Runbook(
                code="RB-HW-01",
                title="Endpoint Diagnostic & Peripheral Reset Guide",
                category="Hardware & Endpoint",
                description="Collects workstation diagnostic report and prepares guided peripheral reset.",
                risk_level="safe",
                requires_approval=False,
                target_service=None,
                estimated_duration_sec=20,
                steps_json=json.dumps([
                    "Generate endpoint diagnostic bundle",
                    "Run USB/Display driver checklist",
                    "Confirm recovery with reporter/operator",
                ]),
                verification_rule="operator_confirmed",
            ),
        ]
        db.add_all(runbooks)
        db.flush()

    # 4. Seed Sample Incidents if empty
    if db.query(Incident).count() == 0:
        reporter = db.query(User).filter(User.username == "reporter").first()
        admin = db.query(User).filter(User.username == "admin").first()
        rb_net = db.query(Runbook).filter(Runbook.code == "RB-NET-01").first()
        rb_app = db.query(Runbook).filter(Runbook.code == "RB-APP-01").first()
        rb_sec = db.query(Runbook).filter(Runbook.code == "RB-SEC-01").first()

        now = datetime.now(timezone.utc)

        inc1 = Incident(
            ticket_key="VGL-1001",
            title="Internal DNS lookups timing out across EU-West microservices",
            description="Multiple services report intermittent NXDOMAIN and >300ms DNS resolution latency on core-dns.",
            affected_system="core-dns",
            environment="production",
            error_logs="WARN dns_resolver: lookup auth.internal timed out after 340ms",
            reporter_id=reporter.id,
            category="Network & Connectivity",
            priority="P2",
            status="triaged",
            ai_status="unavailable",
            triage_engine="rule_based_fallback",
            ai_summary="[P2 | Network & Connectivity] Internal DNS lookups timing out across EU-West microservices",
            ai_reasoning="Matched DNS/latency symptoms in production environment. Recommended safe cache flush runbook RB-NET-01.",
            ai_confidence=0.82,
            ai_error_detail="Seeded sample incident prior to live Gemini triage.",
            recommended_runbook_id=rb_net.id if rb_net else None,
            verification_status="pending",
            created_at=now - timedelta(hours=3),
            updated_at=now - timedelta(hours=3),
        )

        inc2 = Incident(
            ticket_key="VGL-1002",
            title="Billing API returning 502 Bad Gateway after cache deploy",
            description="Customers attempting checkout receive HTTP 502 from billing-api edge workers.",
            affected_system="billing-api",
            environment="production",
            error_logs="ERR upstream billing-api returned 502 Bad Gateway",
            reporter_id=reporter.id,
            assigned_to=admin.full_name,
            category="Application & API",
            priority="P2",
            status="resolved",
            ai_status="unavailable",
            triage_engine="rule_based_fallback",
            ai_summary="[P2 | Application & API] Billing API returning 502 Bad Gateway after cache deploy",
            ai_reasoning="Edge worker cache corruption triggered 502s. Resolved via RB-APP-01 and verified healthy.",
            ai_confidence=0.85,
            recommended_runbook_id=rb_app.id if rb_app else None,
            verification_status="passed",
            verification_notes="billing-api health probe returned HTTP 200 OK (latency=48ms, error_rate=0.1%).",
            created_at=now - timedelta(hours=6),
            updated_at=now - timedelta(hours=5, minutes=42),
            resolved_at=now - timedelta(hours=5, minutes=42),
        )

        inc3 = Incident(
            ticket_key="VGL-1003",
            title="Brute force login spike detected on SSO Auth Gateway",
            description="Over 4,500 failed login attempts in 5 minutes from suspicious external IP block.",
            affected_system="auth-gateway",
            environment="production",
            error_logs="ALERT brute force threshold exceeded from 198.51.100.0/24",
            reporter_id=admin.id,
            category="Security & Compliance",
            priority="P1",
            status="awaiting_approval",
            ai_status="unavailable",
            triage_engine="rule_based_fallback",
            ai_summary="[P1 | Security & Compliance] Brute force login spike detected on SSO Auth Gateway",
            ai_reasoning="Active credential stuffing / brute force pattern in production. Requires RB-SEC-01 with operator approval.",
            ai_confidence=0.88,
            recommended_runbook_id=rb_sec.id if rb_sec else None,
            verification_status="pending",
            escalated_to="Tier-2 Security & Infrastructure Lead",
            escalation_reason="P1 Security incident awaiting approval for sensitive containment runbook RB-SEC-01.",
            escalated_at=now - timedelta(minutes=40),
            created_at=now - timedelta(minutes=45),
            updated_at=now - timedelta(minutes=40),
        )

        db.add_all([inc1, inc2, inc3])
        db.flush()

        db.add_all([
            ActionHistory(
                incident_id=inc1.id,
                actor_id=reporter.id,
                actor_name=reporter.full_name,
                action_type="created",
                message="Incident VGL-1001 submitted for 'core-dns' (production).",
                created_at=now - timedelta(hours=3),
            ),
            ActionHistory(
                incident_id=inc1.id,
                actor_name="Vigiloops Runbook Engine",
                action_type="runbook_recommended",
                message="Recommended safe runbook RB-NET-01: DNS Resolver Cache Flush & Socket Probe.",
                created_at=now - timedelta(hours=3),
            ),
            ActionHistory(
                incident_id=inc2.id,
                actor_id=reporter.id,
                actor_name=reporter.full_name,
                action_type="created",
                message="Incident VGL-1002 submitted for 'billing-api' (production).",
                created_at=now - timedelta(hours=6),
            ),
            ActionHistory(
                incident_id=inc2.id,
                actor_id=admin.id,
                actor_name=admin.full_name,
                action_type="remediation_executed",
                message="Executed safe runbook RB-APP-01. Ticket moved to 'verifying'.",
                created_at=now - timedelta(hours=5, minutes=48),
            ),
            ActionHistory(
                incident_id=inc2.id,
                actor_id=admin.id,
                actor_name=admin.full_name,
                action_type="verification_passed",
                message="All post-remediation verification checks passed. Status marked 'resolved'.",
                created_at=now - timedelta(hours=5, minutes=42),
            ),
            ActionHistory(
                incident_id=inc3.id,
                actor_id=admin.id,
                actor_name=admin.full_name,
                action_type="created",
                message="Incident VGL-1003 submitted for 'auth-gateway' (production).",
                created_at=now - timedelta(minutes=45),
            ),
            ActionHistory(
                incident_id=inc3.id,
                actor_id=admin.id,
                actor_name=admin.full_name,
                action_type="approval_requested",
                message="Sensitive runbook RB-SEC-01 requires approval before execution.",
                created_at=now - timedelta(minutes=40),
            ),
        ])

        if rb_sec:
            db.add(
                ApprovalRequest(
                    incident_id=inc3.id,
                    runbook_id=rb_sec.id,
                    requested_by_id=admin.id,
                    status="pending",
                    justification="Quarantine attacking IP block and revoke compromised SSO sessions.",
                    created_at=now - timedelta(minutes=40),
                )
            )

    db.commit()
