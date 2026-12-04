import json
from types import SimpleNamespace
from app.config import settings
from .conftest import get_auth_headers


def test_submit_incident_honest_fallback_without_gemini_key(client):
    headers = get_auth_headers(client, "reporter", "Reporter@123")
    resp = client.post(
        "/api/incidents",
        json={
            "title": "Database connection pool exhausted in production",
            "description": "PostgreSQL queries are timing out due to idle connection pool exhaustion.",
            "affected_system": "postgres-primary",
            "environment": "production",
            "error_logs": "FATAL: remaining connection slots are reserved; deadlock detected",
            "auto_remediate_if_safe": False,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    inc = resp.json()
    assert inc["category"] == "Database & Storage"
    assert inc["priority"] in {"P1", "P2"}
    assert inc["ai_status"] == "unavailable"
    assert inc["triage_engine"] == "rule_based_fallback"
    assert inc["recommended_runbook"]["code"] in {"RB-DB-01", "RB-DB-02"}
    assert len(inc["history"]) >= 3


def test_submit_incident_with_mocked_gemini_ai(client, monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "fake-test-key-for-mock")

    class FakeModels:
        def generate_content(self, **kwargs):
            return SimpleNamespace(
                text=json.dumps({
                    "category": "Network & Connectivity",
                    "priority": "P2",
                    "summary": "Core DNS resolver cache stale causing 300ms lookup delays.",
                    "reasoning": "DNS latency and NXDOMAIN spikes point to stale resolver cache.",
                    "confidence": 0.94,
                    "recommended_runbook_code": "RB-NET-01",
                })
            )

    class FakeClient:
        def __init__(self, api_key):
            self.models = FakeModels()

    import google.genai as genai
    monkeypatch.setattr(genai, "Client", FakeClient)

    headers = get_auth_headers(client, "operator", "Operator@123")
    resp = client.post(
        "/api/incidents",
        json={
            "title": "Core DNS slow resolution on EU nodes",
            "description": "Services hitting core-dns see 340ms resolution delays.",
            "affected_system": "core-dns",
            "environment": "production",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    inc = resp.json()
    assert inc["ai_status"] == "gemini_success"
    assert inc["triage_engine"] == "gemini"
    assert inc["category"] == "Network & Connectivity"
    assert inc["priority"] == "P2"
    assert inc["recommended_runbook"]["code"] == "RB-NET-01"


def test_duplicate_detection_flags_matching_incident(client):
    headers = get_auth_headers(client, "reporter", "Reporter@123")
    first = client.post(
        "/api/incidents",
        json={
            "title": "SSO login failing with 401 token expired error",
            "description": "Users in engineering cannot authenticate through auth-gateway SSO login.",
            "affected_system": "auth-gateway",
            "environment": "staging",
        },
        headers=headers,
    )
    assert first.status_code == 201

    second = client.post(
        "/api/incidents",
        json={
            "title": "SSO login failing with 401 token expired error",
            "description": "Users in engineering cannot authenticate through auth-gateway SSO login.",
            "affected_system": "auth-gateway",
            "environment": "staging",
        },
        headers=headers,
    )
    assert second.status_code == 201
    dup = second.json()
    assert dup["duplicate_of_id"] == first.json()["id"]
    assert dup["similarity_score"] >= 0.72
    assert dup["status"] == "duplicate"


def test_p1_critical_incident_auto_escalates(client):
    headers = get_auth_headers(client, "reporter", "Reporter@123")
    resp = client.post(
        "/api/incidents",
        json={
            "title": "Complete production outage on checkout billing API",
            "description": "All users experiencing 503 service unavailable and payment failed across production.",
            "affected_system": "billing-api",
            "environment": "production",
        },
        headers=headers,
    )
    assert resp.status_code == 201
    inc = resp.json()
    assert inc["priority"] == "P1"
    assert inc["status"] == "escalated"
    assert inc["escalated_to"] == "Tier-2 On-Call SRE"
