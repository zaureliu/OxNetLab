"""Deterministic health classifier: no extra probes, no I/O."""
from app.collectors.system_collector import select_active_interface
from app.services.health_service import (
    CRITICAL,
    HEALTHY,
    INITIALIZING,
    UNKNOWN,
    WARNING,
    build_overview,
    classify_app,
    classify_dns,
    classify_gateway,
    classify_internet,
    classify_local_interface,
    is_private_address,
)

SETTINGS = {
    "cpu_threshold_percent": "90.0",
    "ram_threshold_percent": "90.0",
    "disk_min_free_gb": "2.0",
}


def _iface(name, is_up=True, ipv4=None, sent=0.0, recv=0.0, bytes_sent=0, bytes_recv=0):
    return {
        "name": name,
        "is_up": is_up,
        "ipv4": ipv4 or [],
        "sent_bps": sent,
        "recv_bps": recv,
        "bytes_sent": bytes_sent,
        "bytes_recv": bytes_recv,
    }


def _target(name, address, online=True, samples=10, latency=12.0, jitter=1.0, loss=0.0, enabled=True,
            consecutive_failures=None):
    if consecutive_failures is None:
        consecutive_failures = 0 if online else samples
    return {
        "id": hash(name) % 10000,
        "name": name,
        "address": address,
        "enabled": enabled,
        "online": online,
        "samples_in_window": samples,
        "consecutive_failures": consecutive_failures,
        "current_latency_ms": latency if online else None,
        "latency_avg_ms": latency if online else None,
        "jitter_ms": jitter if online else None,
        "packet_loss_pct": loss,
    }


def _snapshot(cpu=10.0, ram=40.0, disk_free=50.0):
    return {"cpu_total": cpu, "ram_percent": ram, "disk_free_gb": disk_free, "disk_percent": 20.0}


def test_private_address_detection():
    assert is_private_address("192.168.0.1")
    assert is_private_address("10.0.0.8")
    assert is_private_address("127.0.0.1")
    assert is_private_address("172.16.5.1")
    assert not is_private_address("1.1.1.1")
    assert not is_private_address("8.8.8.8")
    assert not is_private_address("example.com")


def test_select_active_interface_prefers_up_non_loopback_with_traffic():
    interfaces = [
        _iface("Loopback Pseudo-Interface 1", ipv4=["127.0.0.1"], sent=999, recv=999),
        _iface("Ethernet", ipv4=["192.168.0.10"], sent=10, recv=100),
        _iface("Wi-Fi", ipv4=["192.168.0.20"], sent=1, recv=2),
    ]
    active = select_active_interface(interfaces)
    assert active is not None
    assert active["name"] == "Ethernet"


def test_local_interface_critical_when_only_loopback_is_up():
    check = classify_local_interface(
        [_iface("Loopback Pseudo-Interface 1", ipv4=["127.0.0.1"])]
    )
    assert check["status"] == CRITICAL


def test_local_interface_healthy_when_ethernet_up():
    check = classify_local_interface([_iface("Ethernet", ipv4=["192.168.0.10"])])
    assert check["status"] == HEALTHY


def test_gateway_offline_requires_three_consecutive_failures():
    short = classify_gateway([_target("Gateway padrão", "192.168.0.1", online=False, samples=2)])
    assert short is not None and short["status"] == WARNING
    single_drop = classify_gateway(
        [_target("Gateway padrão", "192.168.0.1", online=False, samples=30, consecutive_failures=1)]
    )
    assert single_drop is not None and single_drop["status"] == WARNING
    mature = classify_gateway([_target("Gateway padrão", "192.168.0.1", online=False, samples=5)])
    assert mature is not None and mature["status"] == CRITICAL
    ok = classify_gateway([_target("Gateway padrão", "192.168.0.1", online=True, latency=1.2)])
    assert ok is not None and ok["status"] == HEALTHY


def test_gateway_skipped_when_unconfigured():
    assert classify_gateway([_target("Localhost", "127.0.0.1")]) is None


def test_internet_all_offline_is_critical():
    check = classify_internet(
        [
            _target("Cloudflare DNS", "1.1.1.1", online=False, samples=5),
            _target("Google DNS", "8.8.8.8", online=False, samples=5),
        ]
    )
    assert check is not None and check["status"] == CRITICAL


def test_internet_partial_outage_is_warning():
    check = classify_internet(
        [
            _target("Cloudflare DNS", "1.1.1.1", online=True),
            _target("Google DNS", "8.8.8.8", online=False, samples=5),
        ]
    )
    assert check is not None and check["status"] == WARNING


def test_dns_all_fail_is_critical():
    assert classify_dns([{"domain": "a.test", "success": False}])["status"] == CRITICAL
    mixed = classify_dns(
        [{"domain": "a.test", "success": True}, {"domain": "b.test", "success": False}]
    )
    assert mixed["status"] == WARNING
    assert classify_dns([{"domain": "a.test", "success": True}])["status"] == HEALTHY


def test_overview_healthy_path():
    result = build_overview(
        database_ok=True,
        collector_running=True,
        last_cycle_ts=1.0,
        snapshot=_snapshot(),
        interfaces=[_iface("Ethernet", ipv4=["192.168.0.10"])],
        targets=[
            _target("Gateway padrão", "192.168.0.1", latency=1.0),
            _target("Cloudflare DNS", "1.1.1.1", latency=14.0),
        ],
        dns_results=[{"domain": "google.com", "success": True}],
        alerts=[],
        settings=SETTINGS,
    )
    assert result["overall"] == HEALTHY
    names = {item["name"] for item in result["checks"]}
    assert names == {"app", "local_interface", "gateway", "internet", "dns"}
    assert result["reasons"] == []


def test_app_initializing_before_first_sample():
    check = classify_app(True, False, initializing=True)
    assert check["status"] == INITIALIZING
    result = build_overview(
        database_ok=True,
        collector_running=False,
        last_cycle_ts=None,
        snapshot=None,
        interfaces=[],
        targets=[],
        dns_results=[],
        alerts=[],
        settings=SETTINGS,
        initializing=True,
    )
    assert result["overall"] == INITIALIZING
    app_check = next(item for item in result["checks"] if item["name"] == "app")
    assert app_check["status"] == INITIALIZING


def test_overview_collector_down_is_critical():
    result = build_overview(
        database_ok=True,
        collector_running=False,
        last_cycle_ts=None,
        snapshot=None,
        interfaces=[],
        targets=[],
        dns_results=[],
        alerts=[],
        settings=SETTINGS,
    )
    assert result["overall"] == CRITICAL
    app_check = next(item for item in result["checks"] if item["name"] == "app")
    assert app_check["status"] == CRITICAL


def test_cpu_above_threshold_is_warning_not_critical():
    result = build_overview(
        database_ok=True,
        collector_running=True,
        last_cycle_ts=1.0,
        snapshot=_snapshot(cpu=96.0),
        interfaces=[_iface("Ethernet", ipv4=["10.0.0.8"])],
        targets=[_target("Cloudflare DNS", "1.1.1.1")],
        dns_results=[{"domain": "google.com", "success": True}],
        alerts=[],
        settings=SETTINGS,
    )
    assert result["overall"] == WARNING
    assert any("CPU" in reason for reason in result["reasons"])


def test_unknown_interface_does_not_outrank_healthy_app_alone():
    check = classify_local_interface([])
    assert check["status"] == UNKNOWN
