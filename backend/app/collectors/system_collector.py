"""System collector: real CPU, RAM, disk, network rates and uptime via psutil.

Network throughput is calculated from differences between consecutive samples
of ``psutil.net_io_counters`` divided by the elapsed time between them.
"""
import logging
import time
from dataclasses import dataclass, field

import psutil

logger = logging.getLogger(__name__)

_BYTES_PER_MB = 1024 * 1024
_BYTES_PER_GB = 1024 * 1024 * 1024


@dataclass
class NetCountersSnapshot:
    ts: float = 0.0
    per_nic: dict[str, tuple[int, int]] = field(default_factory=dict)
    totals: dict[str, int] = field(default_factory=dict)


def _safe_disk_usage(mountpoint: str) -> tuple[float, float, float] | None:
    try:
        usage = psutil.disk_usage(mountpoint)
        return (
            usage.total / _BYTES_PER_GB,
            usage.free / _BYTES_PER_GB,
            usage.percent,
        )
    except (PermissionError, OSError) as exc:
        logger.debug("Disk %s unavailable: %s", mountpoint, exc)
        return None


class SystemCollector:
    """Stateful collector; keeps the previous network counters to derive rates."""

    def __init__(self) -> None:
        self._previous_net: NetCountersSnapshot | None = None
        self._last_interfaces: list[dict] | None = None
        # Prime cpu_percent so subsequent calls report a real interval-based value.
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)

    def collect(self) -> dict:
        now = time.time()
        boot_ts = psutil.boot_time()

        cpu_total = psutil.cpu_percent(interval=None)
        cpu_per_core = psutil.cpu_percent(interval=None, percpu=True)
        freq = psutil.cpu_freq()
        virtual = psutil.virtual_memory()

        disks: list[dict] = []
        total_gb = free_gb = used_gb = 0.0
        for partition in psutil.disk_partitions(all=False):
            if "cdrom" in partition.opts.lower() or not partition.fstype:
                continue
            stats = _safe_disk_usage(partition.mountpoint)
            if stats is None:
                continue
            d_total, d_free, d_percent = stats
            d_used = d_total - d_free
            disks.append(
                {
                    "mount": partition.mountpoint,
                    "total_gb": round(d_total, 2),
                    "free_gb": round(d_free, 2),
                    "used_gb": round(d_used, 2),
                    "percent": round(d_percent, 1),
                }
            )
            total_gb += d_total
            free_gb += d_free
            used_gb += d_used

        disk_percent = round((used_gb / total_gb) * 100, 1) if total_gb > 0 else 0.0

        upload_bps, download_bps, interfaces = self._collect_network(now)

        snapshot = {
            "ts": now,
            "cpu_total": round(cpu_total, 1),
            "cpu_per_core": [round(value, 1) for value in cpu_per_core],
            "cpu_freq_mhz": round(freq.current, 0) if freq and freq.current else None,
            "ram_used_mb": round(virtual.used / _BYTES_PER_MB, 1),
            "ram_available_mb": round(virtual.available / _BYTES_PER_MB, 1),
            "ram_percent": round(virtual.percent, 1),
            "disks": disks,
            "disk_total_gb": round(total_gb, 2),
            "disk_free_gb": round(free_gb, 2),
            "disk_percent": disk_percent,
            "upload_bps": upload_bps,
            "download_bps": download_bps,
            "uptime_seconds": round(max(0.0, now - boot_ts), 0),
            "process_count": len(psutil.pids()),
        }
        return snapshot

    def _collect_network(self, now: float) -> tuple[float, float, list[dict]]:
        counters = psutil.net_io_counters(pernic=True)
        addresses = psutil.net_if_addrs()
        interface_stats = psutil.net_if_stats()

        current = NetCountersSnapshot(ts=now)
        for name, nic in counters.items():
            current.per_nic[name] = (nic.bytes_sent, nic.bytes_recv)

        elapsed = 0.0
        if self._previous_net is not None:
            elapsed = max(0.001, now - self._previous_net.ts)

        interfaces: list[dict] = []
        upload_bps = download_bps = 0.0

        for name in sorted(set(counters) | set(addresses)):
            nic = counters.get(name)
            sent_bps = recv_bps = 0.0
            if nic is not None:
                previous = self._previous_net.per_nic.get(name) if self._previous_net else None
                if previous is not None and elapsed > 0:
                    sent_bps = max(0.0, (nic.bytes_sent - previous[0]) / elapsed)
                    recv_bps = max(0.0, (nic.bytes_recv - previous[1]) / elapsed)
                # Loopback traffic is excluded from the aggregate host rates.
                stats = interface_stats.get(name)
                is_loopback = bool(stats and stats.isup is False) or name.lower() in {"loopback", "lo"}
                if not is_loopback and (sent_bps > 0 or recv_bps > 0):
                    upload_bps += sent_bps
                    download_bps += recv_bps

            ipv4: list[str] = []
            ipv6: list[str] = []
            mac: str | None = None
            for addr in addresses.get(name, []):
                family = int(addr.family)
                if family == 2:  # AF_INET
                    ipv4.append(addr.address)
                elif family in (23, 30):  # AF_INET6 (Windows/Linux value)
                    ipv6.append(addr.address.split("%")[0])
                elif family == -1 or family == 18:  # AF_LINK variants
                    mac = addr.address

            if_stats = interface_stats.get(name)
            interfaces.append(
                {
                    "name": name,
                    "ipv4": ipv4,
                    "ipv6": ipv6,
                    "mac": mac,
                    "is_up": if_stats.isup if if_stats else None,
                    "speed_mbps": if_stats.speed if if_stats and if_stats.speed > 0 else None,
                    "sent_bps": round(sent_bps, 1),
                    "recv_bps": round(recv_bps, 1),
                    "bytes_sent": nic.bytes_sent if nic else 0,
                    "bytes_recv": nic.bytes_recv if nic else 0,
                }
            )

        self._previous_net = current
        self._last_interfaces = interfaces
        return round(upload_bps, 1), round(download_bps, 1), interfaces

    def collect_network_view(self) -> tuple[float, float, list[dict]]:
        """Return the most recent network view without forcing a new sample."""
        if self._last_interfaces is None:
            return self._collect_network(time.time())
        upload_bps = sum(iface["sent_bps"] for iface in self._last_interfaces if iface["name"].lower() not in {"loopback", "lo"})
        download_bps = sum(iface["recv_bps"] for iface in self._last_interfaces if iface["name"].lower() not in {"loopback", "lo"})
        return round(upload_bps, 1), round(download_bps, 1), self._last_interfaces


_collector: SystemCollector | None = None


def get_system_collector() -> SystemCollector:
    global _collector
    if _collector is None:
        _collector = SystemCollector()
    return _collector


def collect_network_only() -> tuple[float, float, list[dict]]:
    """Expose the latest cached network view without resetting rate state."""
    return get_system_collector().collect_network_view()


def live_process_count() -> int:
    """Current process count; ``process_count`` is not persisted per sample."""
    return len(psutil.pids())


def reset_collector() -> None:
    """Used by tests to obtain a fresh stateful collector."""
    global _collector
    _collector = SystemCollector()
