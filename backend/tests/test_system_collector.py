"""Real system collector execution against the live Windows machine."""
from app.collectors.system_collector import SystemCollector


def test_collect_returns_real_values():
    collector = SystemCollector()
    first = collector.collect()

    assert 0.0 <= first["cpu_total"] <= 100.0
    assert len(first["cpu_per_core"]) >= 1
    assert all(0.0 <= core <= 100.0 for core in first["cpu_per_core"])
    assert 0.0 <= first["ram_percent"] <= 100.0
    assert first["ram_used_mb"] > 0
    assert first["ram_available_mb"] >= 0
    assert abs(first["ram_used_mb"] + first["ram_available_mb"]) > 0
    assert first["disks"], "at least one usable disk partition expected"
    for disk in first["disks"]:
        assert disk["total_gb"] > 0
        assert disk["free_gb"] >= 0
        assert 0.0 <= disk["percent"] <= 100.0
    assert first["uptime_seconds"] > 0
    assert first["process_count"] > 0


def test_network_rates_computed_from_deltas():
    import time

    collector = SystemCollector()
    collector.collect()  # establishes the counter baseline

    time.sleep(0.3)
    second = collector.collect()

    assert second["upload_bps"] >= 0.0
    assert second["download_bps"] >= 0.0
    interfaces = collector.collect_network_view()[2]
    names = [iface["name"] for iface in interfaces]
    assert any(name for name in names if "loopback" not in name.lower())
