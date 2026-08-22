"""Health endpoint contract tests."""


def test_health_reports_core_state(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["app"] == "OxNetLab"
    assert body["database_ok"] is True
    assert body["status"] in {"ok", "degraded"}
    assert isinstance(body["version"], str) and body["version"]
    assert "timestamp" in body
    assert "collector_running" in body


def test_health_collector_disabled_in_tests(client):
    # OXNET_DISABLE_BACKGROUND=1 keeps the loop off; health must reflect it honestly.
    body = client.get("/api/health").json()
    assert body["collector_running"] is False
