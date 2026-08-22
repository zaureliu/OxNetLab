"""HTTP monitor API: CRUD plus a real negative check against a closed local port."""
from app.collectors.http_check_service import classify_status


def test_endpoint_crud_cycle(client):
    created = client.post(
        "/api/http-monitor/endpoints",
        json={"name": "Example", "url": "https://example.com"},
    )
    assert created.status_code == 201
    endpoint_id = created.json()["id"]
    assert created.json()["online"] is None

    dup_name = client.post("/api/http-monitor/endpoints", json={"name": "Example", "url": "https://other.com"})
    assert dup_name.status_code == 409

    bad_url = client.post("/api/http-monitor/endpoints", json={"name": "NoScheme", "url": "ftp://files.com"})
    assert bad_url.status_code == 422

    patched = client.patch(f"/api/http-monitor/endpoints/{endpoint_id}", json={"enabled": False})
    assert patched.status_code == 200 and patched.json()["enabled"] is False

    deleted = client.delete(f"/api/http-monitor/endpoints/{endpoint_id}")
    assert deleted.status_code == 204
    assert client.delete(f"/api/http-monitor/endpoints/{endpoint_id}").status_code == 404


def test_real_check_against_closed_port_records_failure(client):
    created = client.post(
        "/api/http-monitor/endpoints",
        json={"name": "ClosedPort", "url": "http://127.0.0.1:9/"},
    )
    endpoint_id = created.json()["id"]

    checked = client.post(f"/api/http-monitor/endpoints/{endpoint_id}/check")
    assert checked.status_code == 201
    body = checked.json()
    assert body["online"] is False
    assert body["status_code"] is None
    assert body["error"], "connection failure must be recorded"
    assert body["duration_ms"] is not None

    listed = client.get("/api/http-monitor/results?endpoint_id={}".format(endpoint_id)).json()
    assert len(listed) == 1

    endpoints = client.get("/api/http-monitor/endpoints").json()
    mine = next(item for item in endpoints if item["id"] == endpoint_id)
    assert mine["online"] is False
    assert mine["last_error"]


def test_classify_status_rule():
    assert classify_status(200) is True
    assert classify_status(302) is True
    assert classify_status(404) is False
    assert classify_status(500) is False
    assert classify_status(None) is False
