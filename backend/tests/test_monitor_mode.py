"""Monitor Mode must block mutations at the backend, not only in the UI."""
from app.paths import monitor_mode_enabled


def test_monitor_mode_env_override(monkeypatch):
    monkeypatch.setenv("OXNET_MONITOR_MODE", "1")
    assert monitor_mode_enabled() is True
    monkeypatch.setenv("OXNET_MONITOR_MODE", "0")
    assert monitor_mode_enabled() is False
    monkeypatch.setenv("OXNET_MONITOR_MODE", "false")
    assert monitor_mode_enabled() is False


def test_lab_mode_allows_mutations(client):
    response = client.post("/api/targets", json={"name": "LabTarget", "address": "10.255.255.1"})
    assert response.status_code == 201
    target_id = response.json()["id"]
    patched = client.patch(f"/api/targets/{target_id}", json={"enabled": False})
    assert patched.status_code == 200
    deleted = client.delete(f"/api/targets/{target_id}")
    assert deleted.status_code == 204


def test_monitor_mode_blocks_target_mutations(client, monkeypatch):
    monkeypatch.setenv("OXNET_MONITOR_MODE", "1")
    created = client.post("/api/targets", json={"name": "Blocked", "address": "10.255.255.2"})
    assert created.status_code == 403
    assert created.json()["code"] == "MONITOR_MODE"
    listed = client.get("/api/targets")
    assert listed.status_code == 200


def test_monitor_mode_blocks_settings_http_dns_ack(client, monkeypatch):
    monkeypatch.setenv("OXNET_MONITOR_MODE", "1")
    assert client.put("/api/settings", json={"values": {"cpu_threshold_percent": "80"}}).status_code == 403
    assert client.put("/api/dns/domains", json={"domains": ["example.com"]}).status_code == 403
    assert client.post("/api/dns/check", json={"domain": "localhost"}).status_code == 403
    assert client.post("/api/http-monitor/endpoints", json={"name": "X", "url": "https://example.com"}).status_code == 403
    assert client.post("/api/alerts/1/ack", json={"acknowledged": True}).status_code == 403
    assert client.get("/api/settings").status_code == 200
    assert client.get("/api/dns/domains").status_code == 200
    assert client.get("/api/http-monitor/endpoints").status_code == 200
    assert client.get("/api/alerts").status_code == 200
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/export/metrics?format=json").status_code == 200


def test_runtime_reports_mode(client, monkeypatch):
    body = client.get("/api/runtime").json()
    assert body["app"] == "OxNetLab"
    assert body["version"]
    assert body["monitor_mode"] is False
    assert body["readonly"] is False
    assert body["bind_host"] == "127.0.0.1"
    monkeypatch.setenv("OXNET_MONITOR_MODE", "1")
    on = client.get("/api/runtime").json()
    assert on["monitor_mode"] is True
    assert on["readonly"] is True
    health = client.get("/api/health").json()
    assert health["monitor_mode"] is True
