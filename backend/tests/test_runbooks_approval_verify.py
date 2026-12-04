from .conftest import get_auth_headers


def test_safe_runbook_requires_verification_before_resolved(client):
    headers = get_auth_headers(client, "operator", "Operator@123")

    # Submit DNS issue (not P1 so it stays triaged)
    create_resp = client.post(
        "/api/incidents",
        json={
            "title": "DNS resolver stale cache in staging",
            "description": "Staging pods report stale DNS entries on core-dns.",
            "affected_system": "core-dns",
            "environment": "staging",
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    inc_id = create_resp.json()["id"]

    # Attempting verify BEFORE running remediation must FAIL honestly
    premature_verify = client.post(
        f"/api/incidents/{inc_id}/verify",
        json={"operator_confirmed": True, "notes": "Trying early close"},
        headers=headers,
    )
    assert premature_verify.status_code == 200
    assert premature_verify.json()["passed"] is False
    assert premature_verify.json()["status_after"] == "escalated"

    # Execute safe runbook RB-NET-01
    exec_resp = client.post(
        f"/api/incidents/{inc_id}/execute-runbook",
        json={"justification": "Clear stale DNS cache"},
        headers=headers,
    )
    assert exec_resp.status_code == 200
    exec_data = exec_resp.json()
    assert exec_data["executed"] is True
    assert exec_data["requires_approval"] is False
    # NEVER resolved immediately! Must be verifying
    assert exec_data["status_after"] == "verifying"

    # Now verify -> passes and marks resolved!
    verify_resp = client.post(
        f"/api/incidents/{inc_id}/verify",
        json={"operator_confirmed": True, "notes": "Confirmed DNS latency < 50ms"},
        headers=headers,
    )
    assert verify_resp.status_code == 200
    vdata = verify_resp.json()
    assert vdata["passed"] is True
    assert vdata["status_after"] == "resolved"


def test_verification_failure_escalates_incident(client):
    headers = get_auth_headers(client, "operator", "Operator@123")
    create_resp = client.post(
        "/api/incidents",
        json={
            "title": "Edge proxy disk space warning",
            "description": "High disk space utilization on edge-proxy node.",
            "affected_system": "edge-proxy",
            "environment": "staging",
            "error_logs": "SIMULATE_VERIFY_FAIL persistent disk pressure",
        },
        headers=headers,
    )
    inc_id = create_resp.json()["id"]

    exec_resp = client.post(f"/api/incidents/{inc_id}/execute-runbook", json={}, headers=headers)
    assert exec_resp.json()["status_after"] == "verifying"

    verify_resp = client.post(f"/api/incidents/{inc_id}/verify", json={}, headers=headers)
    assert verify_resp.json()["passed"] is False
    assert verify_resp.json()["status_after"] == "escalated"


def test_sensitive_runbook_requires_approval_then_executes(client):
    rep_headers = get_auth_headers(client, "reporter", "Reporter@123")
    op_headers = get_auth_headers(client, "operator", "Operator@123")

    create_resp = client.post(
        "/api/incidents",
        json={
            "title": "Suspicious unauthorized brute force traffic on auth-gateway",
            "description": "Repeated credential stuffing attack detected from external IP.",
            "affected_system": "auth-gateway",
            "environment": "staging",
        },
        headers=rep_headers,
    )
    inc_id = create_resp.json()["id"]

    # Reporter requests execution of recommended sensitive runbook RB-SEC-01
    exec_resp = client.post(
        f"/api/incidents/{inc_id}/execute-runbook",
        json={"justification": "Block attacker IP"},
        headers=rep_headers,
    )
    assert exec_resp.status_code == 200
    data = exec_resp.json()
    assert data["executed"] is False
    assert data["requires_approval"] is True
    assert data["status_after"] == "awaiting_approval"
    approval_id = data["approval_request_id"]

    # Operator approves and executes
    approve_resp = client.post(
        f"/api/runbooks/approvals/{approval_id}/decide",
        json={"decision": "approve", "comment": "Approved by SRE", "execute_immediately": True},
        headers=op_headers,
    )
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "executed"

    # Verify transitions to resolved
    verify_resp = client.post(f"/api/incidents/{inc_id}/verify", json={}, headers=op_headers)
    assert verify_resp.json()["passed"] is True
    assert verify_resp.json()["status_after"] == "resolved"
