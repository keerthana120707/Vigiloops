from .conftest import get_auth_headers


def test_analytics_summary_and_exports(client):
    headers = get_auth_headers(client, "admin", "Admin@123")

    summary = client.get("/api/analytics/summary", headers=headers)
    assert summary.status_code == 200
    data = summary.json()
    assert data["total_incidents"] >= 3
    assert "P1" in data["by_priority"]
    assert len(data["recent_timeline"]) >= 1

    csv_resp = client.get("/api/analytics/export?format=csv", headers=headers)
    assert csv_resp.status_code == 200
    assert "ticket_key,title,affected_system" in csv_resp.text

    json_resp = client.get("/api/analytics/export?format=json", headers=headers)
    assert json_resp.status_code == 200
    assert json_resp.json()["count"] >= 3
