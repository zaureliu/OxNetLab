"""System collector: real CPU, RAM, disk, network rates and uptime via psutil.

Network and disk throughput are calculated from differences between consecutive
samples of the OS counters divided by elapsed time. Top-process listing uses
non-blocking cpu_percent (primed at init) and is capped at five rows.
"""
from __future__ import annotations

import logging
import os
import platform
import socket
import time
from dataclasses import dataclass, field

import psutil

logger = logging.getLogger(__name__)

_BYTES_PER_MB = 1024 * 1024
_BYTES_PER_GB = 1024 * 1024 * 1024
_LOOPBACK_NAMES = {"loopback", "lo", "localhost"}
_TCP_INTERVAL_SECONDS = 15.0
_TOP_PROCESS_LIMIT = 5
_SKIP_PROCESS_NAMES = {"system idle process", "idle"}


def host_identity() -> tuple[str, str]:
    """Local hostname and OS label. No user names or filesystem paths."""
    hostname = socket.gethostname() or ""
    os_name = f"{platform.system()} {platform.release()}".strip()
    return hostname, os_name


def _is_loopback_iface(iface: dict) -> bool:
    name = str(iface.get("name") or "").lower()
    if "loopback" in name or name in _LOOPBACK_NAMES:
        return True
    ipv4 = iface.get("ipv4") or []
    return bool(ipv4) and all(str(addr).startswith("127.") for addr in ipv4)


def select_active_interface(interfaces: list[dict]) -> dict | None:
    """Pick the most relevant non-loopback interface for the dashboard."""
    ranked = [iface for iface in interfaces if not _is_loopback_iface(iface) and iface.get("is_up")]
    if not ranked:
        ranked = [iface for iface in interfaces if not _is_loopback_iface(iface)]
    if not ranked:
        return None

    def score(iface: dict) -> tuple[int, float]:
        has_ip = 1 if iface.get("ipv4") else 0
        traffic = float(iface.get("sent_bps") or 0.0) + float(iface.get("recv_bps") or 0.0)
        return (has_ip, traffic)

    return max(ranked, key=score)


# Volume health — single source of truth (percent always; absolute GB only on large volumes).
DISK_WARN_PERCENT = 85.0
DISK_CRIT_PERCENT = 95.0
DISK_ABS_MIN_TOTAL_GB = 8.0
DISK_WARN_FREE_GB = 2.0


def disk_health(
    percent: float,
    free_gb: float,
    total_gb: float | None = None,
    min_free_gb: float = DISK_WARN_FREE_GB,
) -> str:
    """Classify a volume from percent used, free space and total size.

    Percent thresholds always apply (92% used is WARNING even on a huge disk).
    Absolute free-space thresholds apply only when ``total_gb`` is unknown or
    at least ``DISK_ABS_MIN_TOTAL_GB``. A 0.2 GB volume that is 6% full is
    therefore HEALTHY, not CRITICAL.
    """
    if percent >= DISK_CRIT_PERCENT:
        return "CRITICAL"
    if percent >= DISK_WARN_PERCENT:
        return "WARNING"
    apply_absolute = total_gb is None or total_gb >= DISK_ABS_MIN_TOTAL_GB
    if apply_absolute:
        crit_free = min_free_gb / 2.0
        if free_gb < crit_free:
            return "CRITICAL"
        if free_gb < min_free_gb:
            return "WARNING"
    return "HEALTHY"


def counter_delta(current: int, previous: int | None) -> int:
    """Non-negative increment between OS counters. Reset/iface change → 0."""
    if previous is None:
        return 0
    if current < previous:
        return 0
    return int(current - previous)


def process_cpu_host_share(process_percent: float | None, logical_cpus: int) -> float | None:
    """Convert psutil process CPU (100% = one logical CPU) into host share."""
    if process_percent is None or logical_cpus <= 0:
        return None
    return round(float(process_percent) / logical_cpus, 1)


def is_noise_process(pid: int, name: str) -> bool:
    """Idle/system placeholders are not useful in a top-process table."""
    if pid == 0:
        return True
    return (name or "").strip().lower() in _SKIP_PROCESS_NAMES


def _mount_key(mount: str) -> str:
    value = (mount or "").strip().rstrip("\\/")
    if len(value) >= 2 and value[1] == ":":
        return value[:2].upper()
    return value.upper()


@dataclass
class NetCountersSnapshot:
    ts: float = 0.0
    per_nic: dict[str, tuple[int, int, int, int, int, int, int, int]] = field(default_factory=dict)


@dataclass
class DiskIoSnapshot:
    ts: float = 0.0
    read_bytes: int = 0
    write_bytes: int = 0
    per_disk: dict[str, tuple[int, int]] = field(default_factory=dict)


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
    """Stateful collector; keeps previous counters to derive rates."""

    def __init__(self) -> None:
        self._previous_net: NetCountersSnapshot | None = None
        self._previous_disk: DiskIoSnapshot | None = None
        self._last_interfaces: list[dict] | None = None
        self._last_snapshot: dict | None = None
        self._last_tcp_ts = 0.0
        self._last_tcp_count: int | None = None
        self._self_proc = psutil.Process(os.getpid())
        self._self_proc.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None)
        psutil.cpu_percent(interval=None, percpu=True)
        # Prime process cpu_percent so the next iteration is interval-based.
        for proc in psutil.process_iter(["cpu_percent"]):
            _ = proc.info

    def collect(self) -> dict:
        now = time.time()
        availability = {
            "cpu": "AVAILABLE",
            "ram": "AVAILABLE",
            "disk": "AVAILABLE",
            "network": "AVAILABLE",
            "identity": "AVAILABLE",
            "process_count": "AVAILABLE",
        }

        try:
            boot_ts = psutil.boot_time()
            uptime_seconds = round(max(0.0, now - boot_ts), 0)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Uptime unavailable: %s", exc)
            uptime_seconds = 0.0
            availability["identity"] = "DEGRADED"

        cpu_total = 0.0
        cpu_per_core: list[float] = []
        cpu_freq_mhz = None
        try:
            cpu_total = round(psutil.cpu_percent(interval=None), 1)
            cpu_per_core = [round(value, 1) for value in psutil.cpu_percent(interval=None, percpu=True)]
            freq = psutil.cpu_freq()
            cpu_freq_mhz = round(freq.current, 0) if freq and freq.current else None
            if not cpu_per_core:
                availability["cpu"] = "DEGRADED"
        except Exception as exc:  # noqa: BLE001
            logger.warning("CPU metrics unavailable: %s", exc)
            availability["cpu"] = "UNAVAILABLE"

        ram_used_mb = ram_available_mb = ram_percent = 0.0
        try:
            virtual = psutil.virtual_memory()
            ram_used_mb = round(virtual.used / _BYTES_PER_MB, 1)
            ram_available_mb = round(virtual.available / _BYTES_PER_MB, 1)
            ram_percent = round(virtual.percent, 1)
        except Exception as exc:  # noqa: BLE001
            logger.warning("RAM metrics unavailable: %s", exc)
            availability["ram"] = "UNAVAILABLE"

        swap_percent = swap_used_mb = None
        try:
            swap = psutil.swap_memory()
            swap_percent = round(swap.percent, 1)
            swap_used_mb = round(swap.used / _BYTES_PER_MB, 1)
        except Exception as exc:  # noqa: BLE001
            logger.debug("Swap unavailable: %s", exc)

        disks, total_gb, free_gb, used_gb, disk_failures, disk_list_ok = self._collect_disks()
        if not disk_list_ok:
            availability["disk"] = "UNAVAILABLE"
        elif not disks:
            availability["disk"] = "UNAVAILABLE"
        elif disk_failures:
            availability["disk"] = "DEGRADED"
        disk_percent = round((used_gb / total_gb) * 100, 1) if total_gb > 0 else 0.0
        disk_read_bps, disk_write_bps, per_disk_io = self._collect_disk_io(now)
        for disk in disks:
            rates = per_disk_io.get(_mount_key(disk["mount"]))
            if rates:
                disk["read_bps"] = rates[0]
                disk["write_bps"] = rates[1]
            disk["health"] = disk_health(disk["percent"], disk["free_gb"], disk.get("total_gb"))

        upload_bps = download_bps = 0.0
        interfaces: list[dict] = []
        try:
            upload_bps, download_bps, interfaces = self._collect_network(now)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Network metrics unavailable: %s", exc)
            availability["network"] = "UNAVAILABLE"
            interfaces = self._last_interfaces or []
            if interfaces:
                availability["network"] = "DEGRADED"
                upload_bps, download_bps, interfaces = self.collect_network_view()

        hostname, os_name = "", ""
        try:
            hostname, os_name = host_identity()
        except Exception as exc:  # noqa: BLE001
            logger.warning("Host identity unavailable: %s", exc)
            availability["identity"] = "UNAVAILABLE" if availability["identity"] == "AVAILABLE" else "DEGRADED"

        process_count = 0
        thread_count = None
        top_processes: list[dict] = []
        try:
            process_count, thread_count, top_processes = self._collect_processes()
        except PermissionError:
            availability["process_count"] = "REQUIRES_ELEVATION"
        except Exception as exc:  # noqa: BLE001
            logger.warning("Process metrics unavailable: %s", exc)
            availability["process_count"] = "UNAVAILABLE"

        tcp_connections = self._collect_tcp_count(now)
        cpu_temp_c = self._cpu_temperature()
        self_cpu, self_rss = self._self_usage()
        logical_cpus = len(cpu_per_core) or 0
        self_cpu_host = process_cpu_host_share(self_cpu, logical_cpus)

        active = select_active_interface(interfaces)
        snapshot = {
            "ts": now,
            "cpu_total": cpu_total,
            "cpu_per_core": cpu_per_core,
            "cpu_freq_mhz": cpu_freq_mhz,
            "ram_used_mb": ram_used_mb,
            "ram_available_mb": ram_available_mb,
            "ram_percent": ram_percent,
            "disks": disks,
            "disk_total_gb": round(total_gb, 2),
            "disk_free_gb": round(free_gb, 2),
            "disk_percent": disk_percent,
            "upload_bps": upload_bps,
            "download_bps": download_bps,
            "uptime_seconds": uptime_seconds,
            "process_count": process_count,
            "hostname": hostname,
            "os_name": os_name,
            "active_interface": active["name"] if active else None,
            "active_ipv4": (active["ipv4"][0] if active and active.get("ipv4") else None),
            "bytes_sent": int(active["bytes_sent"]) if active else 0,
            "bytes_recv": int(active["bytes_recv"]) if active else 0,
            "availability": availability,
            "thread_count": thread_count,
            "swap_percent": swap_percent,
            "swap_used_mb": swap_used_mb,
            "disk_read_bps": disk_read_bps,
            "disk_write_bps": disk_write_bps,
            "packets_sent": int(active["packets_sent"]) if active else None,
            "packets_recv": int(active["packets_recv"]) if active else None,
            "errors_in": int(active["errors_in"]) if active else None,
            "errors_out": int(active["errors_out"]) if active else None,
            "drops_in": int(active["drops_in"]) if active else None,
            "drops_out": int(active["drops_out"]) if active else None,
            "errors_in_delta": int(active["errors_in_delta"]) if active else None,
            "errors_out_delta": int(active["errors_out_delta"]) if active else None,
            "drops_in_delta": int(active["drops_in_delta"]) if active else None,
            "drops_out_delta": int(active["drops_out_delta"]) if active else None,
            "tcp_connections": tcp_connections,
            "link_speed_mbps": int(active["speed_mbps"]) if active and active.get("speed_mbps") else None,
            "link_util_pct": float(active["link_util_pct"]) if active and active.get("link_util_pct") is not None else None,
            "top_processes": top_processes,
            "self_cpu_percent": self_cpu,
            "self_cpu_host_pct": self_cpu_host,
            "self_rss_mb": self_rss,
            "cpu_temp_c": cpu_temp_c,
        }
        self._last_snapshot = snapshot
        return snapshot

    def _collect_disks(self) -> tuple[list[dict], float, float, float, int, bool]:
        disks: list[dict] = []
        total_gb = free_gb = used_gb = 0.0
        disk_failures = 0
        try:
            partitions = psutil.disk_partitions(all=False)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Disk list unavailable: %s", exc)
            return [], 0.0, 0.0, 0.0, 0, False
        for partition in partitions:
            try:
                if "cdrom" in partition.opts.lower() or not partition.fstype:
                    continue
            except Exception:
                continue
            stats = _safe_disk_usage(partition.mountpoint)
            if stats is None:
                disk_failures += 1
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
                    "read_bps": None,
                    "write_bps": None,
                    "health": "HEALTHY",
                }
            )
            total_gb += d_total
            free_gb += d_free
            used_gb += d_used
        return disks, total_gb, free_gb, used_gb, disk_failures, True

    def _collect_disk_io(self, now: float) -> tuple[float | None, float | None, dict[str, tuple[float, float]]]:
        try:
            total = psutil.disk_io_counters()
            per = psutil.disk_io_counters(perdisk=True) or {}
        except Exception as exc:  # noqa: BLE001
            logger.debug("Disk IO unavailable: %s", exc)
            return None, None, {}
        if total is None:
            return None, None, {}
        current = DiskIoSnapshot(ts=now, read_bytes=int(total.read_bytes), write_bytes=int(total.write_bytes))
        for name, nic in per.items():
            current.per_disk[_mount_key(name)] = (int(nic.read_bytes), int(nic.write_bytes))
        read_bps = write_bps = None
        per_rates: dict[str, tuple[float, float]] = {}
        prev = self._previous_disk
        if prev is not None:
            elapsed = max(0.001, now - prev.ts)
            read_bps = round(max(0.0, (current.read_bytes - prev.read_bytes) / elapsed), 1)
            write_bps = round(max(0.0, (current.write_bytes - prev.write_bytes) / elapsed), 1)
            for key, (rbytes, wbytes) in current.per_disk.items():
                old = prev.per_disk.get(key)
                if old is None:
                    continue
                per_rates[key] = (
                    round(max(0.0, (rbytes - old[0]) / elapsed), 1),
                    round(max(0.0, (wbytes - old[1]) / elapsed), 1),
                )
        self._previous_disk = current
        return read_bps, write_bps, per_rates

    def _nic_tuple(self, nic) -> tuple[int, int, int, int, int, int, int, int]:
        return (
            int(nic.bytes_sent),
            int(nic.bytes_recv),
            int(getattr(nic, "packets_sent", 0) or 0),
            int(getattr(nic, "packets_recv", 0) or 0),
            int(getattr(nic, "errin", 0) or 0),
            int(getattr(nic, "errout", 0) or 0),
            int(getattr(nic, "dropin", 0) or 0),
            int(getattr(nic, "dropout", 0) or 0),
        )

    def _collect_network(self, now: float) -> tuple[float, float, list[dict]]:
        counters = psutil.net_io_counters(pernic=True)
        addresses = psutil.net_if_addrs()
        interface_stats = psutil.net_if_stats()

        current = NetCountersSnapshot(ts=now)
        for name, nic in counters.items():
            current.per_nic[name] = self._nic_tuple(nic)

        elapsed = 0.0
        if self._previous_net is not None:
            elapsed = max(0.001, now - self._previous_net.ts)

        interfaces: list[dict] = []
        for name in sorted(set(counters) | set(addresses)):
            nic = counters.get(name)
            sent_bps = recv_bps = 0.0
            packets_sent = packets_recv = errors_in = errors_out = drops_in = drops_out = 0
            bytes_sent = bytes_recv = 0
            previous = None
            if nic is not None:
                bytes_sent, bytes_recv, packets_sent, packets_recv, errors_in, errors_out, drops_in, drops_out = self._nic_tuple(nic)
                previous = self._previous_net.per_nic.get(name) if self._previous_net else None
                if previous is not None and elapsed > 0:
                    sent_bps = max(0.0, (bytes_sent - previous[0]) / elapsed)
                    recv_bps = max(0.0, (bytes_recv - previous[1]) / elapsed)
            prev_err_in = previous[4] if previous else None
            prev_err_out = previous[5] if previous else None
            prev_drop_in = previous[6] if previous else None
            prev_drop_out = previous[7] if previous else None
            errors_in_delta = counter_delta(errors_in, prev_err_in)
            errors_out_delta = counter_delta(errors_out, prev_err_out)
            drops_in_delta = counter_delta(drops_in, prev_drop_in)
            drops_out_delta = counter_delta(drops_out, prev_drop_out)

            ipv4: list[str] = []
            ipv6: list[str] = []
            mac: str | None = None
            for addr in addresses.get(name, []):
                family = int(addr.family)
                if family == 2:
                    ipv4.append(addr.address)
                elif family in (23, 30):
                    ipv6.append(addr.address.split("%")[0])
                elif family == -1 or family == 18:
                    mac = addr.address

            if_stats = interface_stats.get(name)
            speed_mbps = if_stats.speed if if_stats and if_stats.speed > 0 else None
            link_util = None
            if speed_mbps:
                capacity = speed_mbps * 1_000_000 / 8.0
                if capacity > 0:
                    link_util = round(min(100.0, 100.0 * (sent_bps + recv_bps) / capacity), 2)
            interfaces.append(
                {
                    "name": name,
                    "ipv4": ipv4,
                    "ipv6": ipv6,
                    "mac": mac,
                    "is_up": if_stats.isup if if_stats else None,
                    "speed_mbps": speed_mbps,
                    "sent_bps": round(sent_bps, 1),
                    "recv_bps": round(recv_bps, 1),
                    "bytes_sent": bytes_sent,
                    "bytes_recv": bytes_recv,
                    "packets_sent": packets_sent,
                    "packets_recv": packets_recv,
                    "errors_in": errors_in,
                    "errors_out": errors_out,
                    "drops_in": drops_in,
                    "drops_out": drops_out,
                    "errors_in_delta": errors_in_delta,
                    "errors_out_delta": errors_out_delta,
                    "drops_in_delta": drops_in_delta,
                    "drops_out_delta": drops_out_delta,
                    "link_util_pct": link_util,
                }
            )

        self._previous_net = current
        self._last_interfaces = interfaces
        upload_bps = sum(iface["sent_bps"] for iface in interfaces if not _is_loopback_iface(iface))
        download_bps = sum(iface["recv_bps"] for iface in interfaces if not _is_loopback_iface(iface))
        return round(upload_bps, 1), round(download_bps, 1), interfaces

    def collect_network_view(self) -> tuple[float, float, list[dict]]:
        if self._last_interfaces is None:
            return self._collect_network(time.time())
        upload_bps = sum(iface["sent_bps"] for iface in self._last_interfaces if not _is_loopback_iface(iface))
        download_bps = sum(iface["recv_bps"] for iface in self._last_interfaces if not _is_loopback_iface(iface))
        return round(upload_bps, 1), round(download_bps, 1), self._last_interfaces

    def _collect_processes(self) -> tuple[int, int | None, list[dict]]:
        rows: list[dict] = []
        thread_total = 0
        count = 0
        for proc in psutil.process_iter(["pid", "name", "cpu_percent", "memory_info", "num_threads"]):
            try:
                info = proc.info
                count += 1
                threads = info.get("num_threads") or 0
                thread_total += int(threads)
                mem = info.get("memory_info")
                rss = int(mem.rss) if mem is not None else 0
                name = str(info.get("name") or "?")
                pid = int(info.get("pid") or 0)
                if is_noise_process(pid, name):
                    continue
                if len(name) > 40:
                    name = name[:37] + "..."
                rows.append(
                    {
                        "pid": pid,
                        "name": name,
                        "cpu_percent": round(float(info.get("cpu_percent") or 0.0), 1),
                        "rss_mb": round(rss / _BYTES_PER_MB, 1),
                    }
                )
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        rows.sort(key=lambda item: (item["cpu_percent"], item["rss_mb"]), reverse=True)
        return count, thread_total, rows[:_TOP_PROCESS_LIMIT]

    def _collect_tcp_count(self, now: float) -> int | None:
        if now - self._last_tcp_ts < _TCP_INTERVAL_SECONDS and self._last_tcp_ts > 0:
            return self._last_tcp_count
        try:
            connections = psutil.net_connections(kind="tcp")
            count = len(connections)
        except (psutil.AccessDenied, PermissionError, OSError):
            count = None
        except Exception as exc:  # noqa: BLE001
            logger.debug("TCP connection count unavailable: %s", exc)
            count = None
        self._last_tcp_ts = now
        self._last_tcp_count = count
        return count

    def _cpu_temperature(self) -> float | None:
        try:
            sensors = psutil.sensors_temperatures()  # type: ignore[attr-defined]
        except (AttributeError, OSError):
            return None
        if not sensors:
            return None
        for name, entries in sensors.items():
            for entry in entries:
                current = getattr(entry, "current", None)
                label = f"{name} {getattr(entry, 'label', '')}".lower()
                if current and any(token in label for token in ("cpu", "core", "package", "k10", "acpi")):
                    return round(float(current), 1)
        for entries in sensors.values():
            for entry in entries:
                current = getattr(entry, "current", None)
                if current:
                    return round(float(current), 1)
        return None

    def _self_usage(self) -> tuple[float | None, float | None]:
        try:
            cpu = round(self._self_proc.cpu_percent(interval=None), 1)
            rss = round(self._self_proc.memory_info().rss / _BYTES_PER_MB, 1)
            return cpu, rss
        except (psutil.Error, OSError):
            return None, None


_collector: SystemCollector | None = None


def get_system_collector() -> SystemCollector:
    global _collector
    if _collector is None:
        _collector = SystemCollector()
    return _collector


def collect_network_only() -> tuple[float, float, list[dict]]:
    return get_system_collector().collect_network_view()


def live_process_count() -> int:
    try:
        return len(psutil.pids())
    except (PermissionError, OSError):
        return 0


def reset_collector() -> None:
    global _collector
    _collector = SystemCollector()
