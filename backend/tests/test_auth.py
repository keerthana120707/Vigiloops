from .conftest import get_auth_headers


def test_login_and_me(client):
    resp = client.post("/api/auth/login", json={"username_or_email": "admin", "password": "Admin@123"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["user"]["role"] == "admin"
    assert data["access_token"]

    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["username"] == "admin"


def test_invalid_login_rejected(client):
    resp = client.post("/api/auth/login", json={"username_or_email": "admin", "password": "WrongPassword"})
    assert resp.status_code == 401


def test_register_and_protected_route(client):
    unauth = client.get("/api/incidents")
    assert unauth.status_code == 401

    reg = client.post(
        "/api/auth/register",
        json={
            "email": "newdev@vigiloops.io",
            "username": "newdev",
            "full_name": "New Developer",
            "department": "Backend",
            "password": "StrongPassword123",
        },
    )
    assert reg.status_code == 201
    assert reg.json()["user"]["role"] == "reporter"

    dup = client.post(
        "/api/auth/register",
        json={
            "email": "newdev@vigiloops.io",
            "username": "newdev",
            "full_name": "Duplicate",
            "department": "Backend",
            "password": "StrongPassword123",
        },
    )
    assert dup.status_code == 409


def test_reporter_cannot_approve_sensitive_runbook(client):
    headers = get_auth_headers(client, "reporter", "Reporter@123")
    approvals = client.get("/api/runbooks/approvals", headers=headers).json()
    pending_id = approvals[0]["id"]
    resp = client.post(
        f"/api/runbooks/approvals/{pending_id}/decide",
        json={"decision": "approve", "comment": "Trying to self-approve"},
        headers=headers,
    )
    assert resp.status_code == 403
