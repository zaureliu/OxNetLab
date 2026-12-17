"""Monitor cycle, retention and WebSocket contract tests (fully local)."""
import asyncio
import json
import time

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.models import MetricSample, PingResult
from app.services.export_service import build_export
from app.services.monitor_service import apply_retention


def test_full_cycle_with_local_targets_only(client):
    """One real monitor cycle restricted to localhost targets/domains."""
    from app.main import app
    from app.services import settings_service
    from app.services.monitor_service import monitor_service

    db = SessionLocal()
    try:
        # Restrict the run to fully local resources so the test is hermetic.
        db.query(PingResult).delete(synchronize_session=False)
        from app.models import Target

        for target in db.query(Target).all():
            target.enabled = target.address == "127.0.0.1"
        settings_service.update_settings(
            db,
            {
                "dns_domains": '["localhost"]',
                "dns_check_interval_seconds": "10",
                "http_check_interval_seconds": "10",
            },
        )
        from app.models import HttpEndpoint

        db.query(HttpEndpoint).update({"enabled": False})
        db.commit()

        settings = settings_service.get_all_settings(db)
        asyncio.run(monitor_service.run_cycle(db, settings))

        assert db.query(MetricSample).count() >= 1
        pings = db.query(PingResult).all()
        assert any(result.success for result in pings), "127.0.0.1 must reply"
        latest = db.query(MetricSample).order_by(MetricSample.ts.desc()).first()
        stored_disks = json.loads(latest.disks_json)
        assert isinstance(stored_disks, list)
    finally:
        db.close()

    body = client.get("/api/metrics/history?minutes=60").json()
    assert body["count"] >= 1
    payload = build_export(SessionLocal(), "metrics", "json", 60, 100)
    assert payload.rows >= 1


def test_retention_removes_only_old_rows(client):
    db = SessionLocal()
    try:
        db.add(MetricSample(ts=time.time(), cpu_total=1.0, cpu_per_core_json="[]",
                            ram_used_mb=1.0, ram_available_mb=2.0, ram_percent=33.0,
                            disk_total_gb=1.0, disk_free_gb=1.0, disk_percent=50.0,
                            disks_json="[]", upload_bps=0.0, download_bps=0.0, uptime_seconds=1.0))
        db.add(MetricSample(ts=1.0, cpu_total=0.0, cpu_per_core_json="[]",
                            ram_used_mb=1.0, ram_available_mb=2.0, ram_percent=33.0,
                            disk_total_gb=1.0, disk_free_gb=1.0, disk_percent=50.0,
                            disks_json="[]", upload_bps=0.0, download_bps=0.0, uptime_seconds=1.0))
        db.commit()
        removed = apply_retention(db, retention_hours=24.0)
        assert removed == 1
        remaining = [row.ts for row in db.query(MetricSample).all()]
        assert len(remaining) == 1 and remaining[0] > 1.0
    finally:
        db.close()


def test_websocket_accepts_and_pongs(client):
    with TestClient(client.app) as ws_client:
        with ws_client.websocket_connect("/ws") as socket:
            socket.send_text("ping")
            message = json.loads(socket.receive_text())
            assert message["type"] == "pong"


def test_websocket_rejects_cross_site_origin(client):
    """A website the user visits must not read the loopback telemetry stream."""
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with TestClient(client.app) as ws_client:
        with pytest.raises(WebSocketDisconnect) as excinfo:
            with ws_client.websocket_connect("/ws", headers={"origin": "https://evil.example"}):
                pass
        assert excinfo.value.code == 1008


def test_websocket_accepts_loopback_origin(client):
    with TestClient(client.app) as ws_client:
        with ws_client.websocket_connect("/ws", headers={"origin": "http://127.0.0.1:5173"}) as socket:
            socket.send_text("ping")
            assert json.loads(socket.receive_text())["type"] == "pong"


def test_websocket_broadcast_reaches_clients(client):
    from app.ws_manager import manager

    received: list[str] = []

    with TestClient(client.app) as ws_client:
        with ws_client.websocket_connect("/ws") as socket:
            async def broadcast_once():
                await manager.broadcast({"type": "metrics", "data": {"cpu_total": 11.5}})

            asyncio.run(broadcast_once())
            received.append(socket.receive_text())

    message = json.loads(received[0])
    assert message["type"] == "metrics"
    assert message["data"]["cpu_total"] == 11.5
