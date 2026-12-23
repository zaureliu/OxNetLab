"""Alert engine: rule builders, dedup, cooldown and auto-resolution."""
from app.database import SessionLocal
from app.services.alert_engine import (
    AlertCondition,
    build_http_conditions,
    build_system_conditions,
    build_target_conditions,
    sync_alerts,
)

SETTINGS = {
    "cpu_threshold_percent": "90.0",
    "ram_threshold_percent": "90.0",
    "disk_min_free_gb": "2.0",
    "latency_threshold_ms": "300.0",
    "packet_loss_threshold_pct": "20.0",
}


def _snapshot(cpu=10.0, ram=40.0, disks=None):
    return {
        "cpu_total": cpu,
        "ram_percent": ram,
        "disks": disks or [{"mount": "C:\\", "free_gb": 50.0, "percent": 30.0, "total_gb": 100.0}],
    }


def test_cpu_ram_disk_rules_fire():
    snapshot = _snapshot(cpu=95.0, ram=96.0, disks=[{"mount": "E:\\", "free_gb": 1.0, "percent": 97.0, "total_gb": 50.0}])
    conditions = build_system_conditions(snapshot, SETTINGS)
    types = {condition.type for condition in conditions}
    assert types == {"cpu_high", "ram_high", "disk_low_free"}
    assert all(condition.severity in {"HIGH", "MEDIUM"} for condition in conditions)


def test_healthy_snapshot_raises_nothing():
    assert build_system_conditions(_snapshot(), SETTINGS) == []


def test_small_volume_does_not_fire_disk_low_free():
    snapshot = _snapshot(disks=[{"mount": "F:\\", "free_gb": 0.2, "percent": 5.7, "total_gb": 0.21}])
    types = {condition.type for condition in build_system_conditions(snapshot, SETTINGS)}
    assert "disk_low_free" not in types


def test_cpu_ram_require_consecutive_samples_when_history_provided():
    settings = {**SETTINGS, "alert_persistence_samples": "3"}
    spike = _snapshot(cpu=99.0, ram=40.0)
    history = [_snapshot(cpu=10.0), _snapshot(cpu=12.0), spike]
    assert build_system_conditions(spike, settings, history) == []

    persistent = [_snapshot(cpu=95.0), _snapshot(cpu=96.0), _snapshot(cpu=97.0)]
    types = {condition.type for condition in build_system_conditions(persistent[-1], settings, persistent)}
    assert types == {"cpu_high"}

    short_window = [_snapshot(cpu=99.0), _snapshot(cpu=99.0)]
    assert build_system_conditions(short_window[-1], settings, short_window) == []


def test_target_rules_offline_latency_loss():
    statuses = [
        {
            "id": 1,
            "name": "Router",
            "address": "192.168.0.1",
            "online": False,
            "samples_in_window": 5,
            "consecutive_failures": 5,
            "last_error": "request timed out",
            "latency_avg_ms": None,
            "packet_loss_pct": 100.0,
        },
        {
            "id": 2,
            "name": "DNS",
            "address": "1.1.1.1",
            "online": True,
            "samples_in_window": 6,
            "latency_avg_ms": 500.0,
            "packet_loss_pct": 33.3,
        },
        {
            "id": 3,
            "name": "OK",
            "address": "8.8.8.8",
            "online": True,
            "samples_in_window": 6,
            "latency_avg_ms": 20.0,
            "packet_loss_pct": 0.0,
        },
    ]
    conditions = build_target_conditions(statuses, SETTINGS)
    by_type = {}
    for condition in conditions:
        by_type.setdefault(condition.type, []).append(condition.source)
    assert by_type["target_offline"] == ["target:1"]
    assert by_type["latency_high"] == ["target:2"]
    assert by_type["packet_loss_high"] == ["target:2"]
    assert all("target:3" != source for sources in by_type.values() for source in sources)


def test_offline_requires_three_consecutive_failures():
    short = [{"id": 7, "name": "X", "address": "a.b", "online": False, "samples_in_window": 2,
              "consecutive_failures": 2, "packet_loss_pct": 100.0}]
    assert build_target_conditions(short, SETTINGS) == []

    # Regression: one dropped probe after a long healthy window is not an
    # offline alert, even though the window itself is mature.
    single_drop = [{"id": 7, "name": "X", "address": "a.b", "online": False, "samples_in_window": 30,
                    "consecutive_failures": 1, "packet_loss_pct": 3.33, "last_error": "request timed out"}]
    assert build_target_conditions(single_drop, SETTINGS) == []

    persistent = [{"id": 7, "name": "X", "address": "a.b", "online": False, "samples_in_window": 30,
                   "consecutive_failures": 3, "packet_loss_pct": 10.0, "last_error": "request timed out"}]
    conditions = build_target_conditions(persistent, SETTINGS)
    assert [condition.type for condition in conditions] == ["target_offline"]
    assert conditions[0].description.startswith("3 consecutive probes failed")


def test_http_rule_only_for_enabled_endpoints():
    statuses = [
        {"id": 1, "name": "Site", "url": "https://x.test", "enabled": True, "online": False, "last_status_code": 500, "last_error": "HTTP 500"},
        {"id": 2, "name": "Disabled", "url": "https://y.test", "enabled": False, "online": False},
        {"id": 3, "name": "Fine", "url": "https://z.test", "enabled": True, "online": True},
    ]
    conditions = build_http_conditions(statuses)
    assert len(conditions) == 1
    assert conditions[0].type == "http_endpoint_down"
    assert conditions[0].source == "http:1"


def test_sync_alerts_dedup_and_resolve():
    db = SessionLocal()
    try:
        condition = AlertCondition(
            type="cpu_high", severity="HIGH", title="CPU high",
            description="CPU at 99%", source="system.cpu", observed=99.0, threshold=90.0,
        )
        created_first, _ = sync_alerts(db, [condition], cooldown_seconds=60.0)
        created_second, _ = sync_alerts(db, [condition], cooldown_seconds=60.0)
        assert len(created_first) == 1
        assert len(created_second) == 0  # deduplicated while still active

        from app.models import Alert

        stored = db.query(Alert).filter(Alert.type == "cpu_high").all()
        assert len(stored) == 1
        assert stored[0].occurrence_count >= 2

        resolved_created, resolved = sync_alerts(db, [], cooldown_seconds=60.0)
        assert resolved_created == []
        assert len(resolved) == 1 and resolved[0].status == "resolved"

        # Cooldown suppresses immediate re-opening after resolution.
        created_third, _ = sync_alerts(db, [condition], cooldown_seconds=3600.0)
        assert created_third == []
    finally:
        db.close()


def test_sync_alerts_reopens_after_cooldown():
    from datetime import datetime, timedelta, timezone

    from app.models import Alert

    db = SessionLocal()
    try:
        condition = AlertCondition(
            type="target_offline", severity="HIGH", title="down",
            description="no reply", source="target:42",
        )
        sync_alerts(db, [condition], cooldown_seconds=0.0)
        sync_alerts(db, [], cooldown_seconds=0.0)

        row = db.query(Alert).filter(Alert.source == "target:42").one()
        past = datetime.now(timezone.utc) - timedelta(hours=2)
        row.resolved_at = past
        db.commit()

        reopened, _ = sync_alerts(db, [condition], cooldown_seconds=60.0)
        assert len(reopened) == 1
    finally:
        db.close()
