"""System/network/metrics API contract tests against the live machine."""
import time


def test_system_current_is_real(client):
    response = client.get("/api/system/current")
    assert response.status_code == 200
    body = response.json()
    assert 0.0 <= body["cpu_total"] <= 100.0
    assert body["ram_percent"] > 0.0
    assert body["uptime_seconds"] > 0
    assert body["process_count"] > 0
    assert body["hostname"]
    assert body["os_name"]


def test_system_latest_404_when_empty(client):
    response = client.get("/api/system/latest")
    if response.status_code == 404:
        assert "No metric sample" in response.json()["detail"]
    else:
        assert response.status_code == 200


def test_system_latest_reports_real_process_count(client):
    """Regression: /latest must not report a hardcoded process_count of 0."""
    import psutil

    from app.database import SessionLocal
    from app.models import MetricSample

    db = SessionLocal()
    try:
        db.add(
            MetricSample(
                ts=time.time(), cpu_total=1.0, cpu_per_core_json="[]",
                ram_used_mb=1.0, ram_available_mb=2.0, ram_percent=33.0,
                disk_total_gb=1.0, disk_free_gb=1.0, disk_percent=50.0,
                disks_json="[]", upload_bps=0.0, download_bps=0.0, uptime_seconds=1.0,
            )
        )
        db.commit()
    finally:
        db.close()

    body = client.get("/api/system/latest").json()
    assert body["process_count"] > 0
    assert body["process_count"] == len(psutil.pids())


def test_network_interfaces_exposed(client):
    response = client.get("/api/network")
    assert response.status_code == 200
    body = response.json()
    assert len(body["interfaces"]) >= 1
    loopback = [iface for iface in body["interfaces"] if "loopback" in iface["name"].lower()]
    assert loopback, "loopback pseudo-interface expected on Windows"
    assert all("name" in iface for iface in body["interfaces"])
    assert "active_interface" in body


def test_metrics_history_persists_and_downsamples(client):
    from app.database import SessionLocal
    from app.models import MetricSample

    db = SessionLocal()
    try:
        base = time.time()
        for i in range(25):
            db.add(
                MetricSample(
                    ts=base - 1000 + i,
                    cpu_total=float(i),
                    cpu_per_core_json="[1.0]",
                    ram_used_mb=1000 + i,
                    ram_available_mb=2000.0,
                    ram_percent=33.0 + i * 0.1,
                    disk_total_gb=500.0,
                    disk_free_gb=100.0,
                    disk_percent=80.0,
                    disks_json="[]",
                    upload_bps=10.0 * i,
                    download_bps=20.0 * i,
                    uptime_seconds=3600.0,
                )
            )
        db.commit()
    finally:
        db.close()

    response = client.get("/api/metrics/history?minutes=60&max_points=10")
    assert response.status_code == 200
    payload = response.json()
    assert payload["count"] == 10
    ts_list = [point["ts"] for point in payload["points"]]
    assert ts_list == sorted(ts_list)
    assert payload["points"][0]["cpu_total"] == 0.0
    assert payload["points"][-1]["cpu_total"] == 24.0

    full = client.get("/api/metrics/history?minutes=60&max_points=300").json()
    assert full["count"] == 25
