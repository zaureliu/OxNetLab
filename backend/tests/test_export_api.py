"""Export endpoints: CSV and JSON rendered from real stored rows."""
import json
import time

from app.database import SessionLocal
from app.models import Alert, MetricSample


def _seed_rows():
    db = SessionLocal()
    try:
        db.add(
            MetricSample(
                ts=time.time(),
                cpu_total=42.5,
                cpu_per_core_json="[40.0, 45.0]",
                ram_used_mb=2048.0,
                ram_available_mb=3072.0,
                ram_percent=40.0,
                disk_total_gb=500.0,
                disk_free_gb=120.0,
                disk_percent=76.0,
                disks_json="[]",
                upload_bps=1024.0,
                download_bps=8192.0,
                uptime_seconds=3600.0,
            )
        )
        db.add(Alert(type="cpu_high", severity="HIGH", title="CPU high", description="d", source="system.cpu"))
        db.commit()
    finally:
        db.close()


def test_export_metrics_csv(client):
    _seed_rows()
    response = client.get("/api/export/metrics?format=csv&minutes=60")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    lines = [line for line in response.text.strip().splitlines() if line]
    assert lines[0].startswith("ts,cpu_total")
    assert len(lines) == 2
    assert "42.5" in lines[1]
    assert "attachment" in response.headers["content-disposition"]


def test_export_alerts_json(client):
    _seed_rows()
    response = client.get("/api/export/alerts?format=json&minutes=60")
    assert response.status_code == 200
    payload = json.loads(response.text)
    assert payload["dataset"] == "alerts"
    assert payload["count"] == 1
    assert payload["rows"][0]["type"] == "cpu_high"


def test_export_rejects_unknown_dataset_and_format(client):
    assert client.get("/api/export/unknown-dataset").status_code == 400
    assert client.get("/api/export/metrics?format=xls").status_code == 422


def test_export_rejects_out_of_range_window(client):
    assert client.get("/api/export/metrics?minutes=999999").status_code == 422


def test_export_ping_includes_target_join(client):
    from app.models import PingResult, Target

    db = SessionLocal()
    try:
        target = Target(name="GW", address="192.168.1.1")
        db.add(target)
        db.commit()
        db.add(PingResult(target_id=target.id, ts=time.time(), success=True, latency_ms=3.25))
        db.commit()
    finally:
        db.close()

    response = client.get("/api/export/ping?format=json")
    payload = json.loads(response.text)
    assert payload["count"] == 1
    assert payload["rows"][0]["target_address"] == "192.168.1.1"


def test_export_csv_neutralizes_formula_injection(client):
    """Regression: user-controlled cells must not start with formula characters."""
    from app.models import PingResult, Target

    db = SessionLocal()
    try:
        db.add(Target(name="=HYPERLINK(\"https://evil.test\")", address="10.9.9.9"))
        db.commit()
        db.add(PingResult(target_id=db.query(Target).filter(Target.address == "10.9.9.9").first().id,
                          ts=time.time(), success=True, latency_ms=1.0))
        db.commit()
    finally:
        db.close()

    response = client.get("/api/export/ping?format=csv&minutes=60")
    assert response.status_code == 200
    assert "'=HYPERLINK" in response.text
    assert "\n=HYPERLINK" not in response.text
