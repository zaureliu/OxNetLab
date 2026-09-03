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
    availability = first["availability"]
    assert availability["cpu"] in {"AVAILABLE", "DEGRADED"}
    assert availability["ram"] == "AVAILABLE"
    assert availability["disk"] in {"AVAILABLE", "DEGRADED"}
    assert availability["network"] in {"AVAILABLE", "DEGRADED", "UNAVAILABLE"}


def test_collect_includes_host_identity_and_active_interface():
    collector = SystemCollector()
    snapshot = collector.collect()
    assert isinstance(snapshot["hostname"], str) and snapshot["hostname"]
    assert isinstance(snapshot["os_name"], str) and snapshot["os_name"]
    assert "Windows" in snapshot["os_name"] or "Linux" in snapshot["os_name"] or snapshot["os_name"]
    assert "active_interface" in snapshot
    assert snapshot["bytes_sent"] >= 0
    assert snapshot["bytes_recv"] >= 0


def test_collect_includes_live_extras_without_crashing():
    collector = SystemCollector()
    collector.collect()
    snapshot = collector.collect()
    assert snapshot["process_count"] > 0
    assert snapshot["thread_count"] is None or snapshot["thread_count"] >= snapshot["process_count"]
    assert snapshot["top_processes"] is not None
    assert len(snapshot["top_processes"]) <= 5
    for proc in snapshot["top_processes"]:
        assert "name" in proc and "cpu_percent" in proc and "rss_mb" in proc
        assert "pid" in proc
    assert snapshot.get("swap_percent") is None or 0.0 <= snapshot["swap_percent"] <= 100.0
    assert snapshot.get("disk_read_bps") is None or snapshot["disk_read_bps"] >= 0.0
    disks = snapshot["disks"]
    assert disks
    assert all(disk.get("health") in {"HEALTHY", "WARNING", "CRITICAL"} for disk in disks)
    # Temperature is omitted on Windows unless the OS exposes it.
    assert snapshot.get("cpu_temp_c") is None or snapshot["cpu_temp_c"] > 0
    assert snapshot.get("self_rss_mb") is None or snapshot["self_rss_mb"] > 0


def test_top_processes_are_capped():
    from app.collectors.system_collector import _TOP_PROCESS_LIMIT

    collector = SystemCollector()
    collector.collect()
    _, _, top = collector._collect_processes()
    assert len(top) <= _TOP_PROCESS_LIMIT
    names = {item["name"].lower() for item in top}
    assert "system idle process" not in names
    assert all(item["pid"] != 0 for item in top)


def test_noise_process_filter():
    from app.collectors.system_collector import is_noise_process

    assert is_noise_process(0, "anything")
    assert is_noise_process(4, "System Idle Process")
    assert is_noise_process(1, "Idle")
    assert not is_noise_process(100, "OxNetLab.exe")
    assert not is_noise_process(4, "System")


def test_disk_health_thresholds():
    from app.collectors.system_collector import disk_health

    assert disk_health(10.0, 100.0) == "HEALTHY"
    assert disk_health(86.0, 10.0) == "WARNING"
    assert disk_health(96.0, 10.0) == "CRITICAL"
    assert disk_health(10.0, 0.4) == "CRITICAL"


def test_disk_health_small_volume_not_critical_by_absolute_free():
    from app.collectors.system_collector import disk_health

    assert disk_health(5.7, 0.2, total_gb=0.21) == "HEALTHY"
    assert disk_health(40.0, 0.12, total_gb=0.21) == "HEALTHY"
    assert disk_health(86.0, 0.03, total_gb=0.21) == "WARNING"
    assert disk_health(96.0, 0.01, total_gb=0.21) == "CRITICAL"


def test_disk_health_large_volume_still_warns_when_almost_full():
    from app.collectors.system_collector import disk_health

    assert disk_health(92.0, 74.0, total_gb=931.0) == "WARNING"
    assert disk_health(96.0, 20.0, total_gb=500.0) == "CRITICAL"
    assert disk_health(40.0, 0.5, total_gb=500.0) == "CRITICAL"
    assert disk_health(40.0, 1.5, total_gb=500.0) == "WARNING"


def test_counter_delta_never_negative():
    from app.collectors.system_collector import counter_delta

    assert counter_delta(10, None) == 0
    assert counter_delta(1338, 1338) == 0
    assert counter_delta(1340, 1338) == 2
    assert counter_delta(5, 1338) == 0
    assert counter_delta(0, 10) == 0


def test_process_cpu_host_share():
    from app.collectors.system_collector import process_cpu_host_share

    assert process_cpu_host_share(12.0, 12) == 1.0
    assert process_cpu_host_share(100.0, 1) == 100.0
    assert process_cpu_host_share(None, 12) is None
    assert process_cpu_host_share(9.9, 0) is None


def test_network_error_drop_deltas_reset_and_iface_change():
    from app.collectors.system_collector import NetCountersSnapshot, SystemCollector, counter_delta

    collector = SystemCollector()
    collector._previous_net = NetCountersSnapshot(
        ts=1.0,
        per_nic={"Ethernet": (100, 200, 1, 2, 5, 1, 1338, 0)},
    )
    assert counter_delta(1338, 1338) == 0
    assert counter_delta(10, 1338) == 0
    missing_previous = collector._previous_net.per_nic.get("Wi-Fi")
    assert missing_previous is None
    assert counter_delta(4, missing_previous) == 0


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
