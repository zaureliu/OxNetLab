"""Settings API: defaults, valid updates and rejection of bad input."""
from app.services.settings_service import DEFAULTS


def test_get_settings_returns_all_defaults(client):
    body = client.get("/api/settings").json()
    values = body["values"]
    for key in DEFAULTS:
        assert key in values
    assert float(values["cpu_threshold_percent"]) == 90.0


def test_put_settings_updates_values(client):
    response = client.put("/api/settings", json={"values": {"cpu_threshold_percent": "75.5"}})
    assert response.status_code == 200
    assert response.json()["values"]["cpu_threshold_percent"] == "75.5"
    assert client.get("/api/settings").json()["values"]["cpu_threshold_percent"] == "75.5"


def test_put_settings_rejects_unknown_key(client):
    response = client.put("/api/settings", json={"values": {"nonsense_key": "1"}})
    assert response.status_code == 400
    assert "unknown setting" in response.json()["detail"]


def test_put_settings_rejects_out_of_range_numbers(client):
    response = client.put("/api/settings", json={"values": {"cpu_threshold_percent": "150"}})
    assert response.status_code == 400
    response = client.put("/api/settings", json={"values": {"collect_interval_seconds": "abc"}})
    assert response.status_code == 400


def test_dns_domains_roundtrip(client):
    response = client.put(
        "/api/settings",
        json={"values": {"dns_domains": '["example.com", "python.org"]'}},
    )
    assert response.status_code == 200

    domains = client.get("/api/dns/domains").json()
    assert domains == {"domains": ["example.com", "python.org"]}

    invalid = client.put("/api/settings", json={"values": {"dns_domains": '["bad domain!!"]'}})
    assert invalid.status_code == 400


def test_alerts_ack_flow(client):
    from app.database import SessionLocal
    from app.models import Alert, utc_now

    db = SessionLocal()
    try:
        alert = Alert(type="test_rule", severity="LOW", title="Test alert", description="d", source="unit")
        db.add(alert)
        db.commit()
        alert_id = alert.id
    finally:
        db.close()

    listed = client.get("/api/alerts?status=active").json()
    assert any(item["id"] == alert_id for item in listed)

    acked = client.post(f"/api/alerts/{alert_id}/ack", json={"acknowledged": True})
    assert acked.status_code == 200 and acked.json()["acknowledged"] is True

    missing = client.post("/api/alerts/999999/ack", json={"acknowledged": True})
    assert missing.status_code == 404


def test_put_settings_rejects_non_finite_numbers(client):
    """Regression: int(float("inf")) raised OverflowError and returned 500."""
    for key, value in (
        ("alert_persistence_samples", "inf"),
        ("alert_persistence_samples", "-inf"),
        ("alert_persistence_samples", "nan"),
        ("cpu_threshold_percent", "inf"),
        ("collect_interval_seconds", "nan"),
    ):
        response = client.put("/api/settings", json={"values": {key: value}})
        assert response.status_code == 400, f"{key}={value} should be rejected"
