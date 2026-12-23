"""Pure statistics helpers for latency series (jitter and packet loss)."""
from dataclasses import dataclass


def compute_jitter_ms(latencies_ms: list[float]) -> float:
    """Mean absolute difference between consecutive samples (RFC 3550 style).

    Returns 0.0 when fewer than two samples are available.
    """
    if len(latencies_ms) < 2:
        return 0.0
    deltas = [abs(latencies_ms[i] - latencies_ms[i - 1]) for i in range(1, len(latencies_ms))]
    return round(sum(deltas) / len(deltas), 2)


def compute_packet_loss_percent(successes: list[bool]) -> float:
    """Packet loss percentage over the provided result window."""
    if not successes:
        return 0.0
    failures = sum(1 for ok in successes if not ok)
    return round(failures * 100.0 / len(successes), 2)


def compute_availability_percent(successes: list[bool]) -> float:
    """Session availability: successful probes over the window."""
    if not successes:
        return 0.0
    ok = sum(1 for item in successes if item)
    return round(ok * 100.0 / len(successes), 1)


def percentile(values: list[float], p: float) -> float | None:
    """Linear-interpolated percentile. ``None`` when fewer than 5 samples."""
    if len(values) < 5:
        return None
    ordered = sorted(values)
    rank = (len(ordered) - 1) * (p / 100.0)
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    frac = rank - low
    return round(ordered[low] * (1.0 - frac) + ordered[high] * frac, 2)


@dataclass
class TargetSummary:
    samples_in_window: int = 0
    consecutive_failures: int = 0
    online: bool | None = None
    current_latency_ms: float | None = None
    latency_min_ms: float | None = None
    latency_max_ms: float | None = None
    latency_avg_ms: float | None = None
    jitter_ms: float | None = None
    packet_loss_pct: float = 0.0
    latency_p95_ms: float | None = None
    session_availability_pct: float = 0.0
    last_check_ts: float | None = None
    last_error: str | None = None


def summarize_ping_window(
    rows: list[tuple[float, bool, float | None, str | None]],
) -> TargetSummary:
    """Summarize ping rows ``(ts, success, latency_ms, error)`` oldest-first.

    The latest row defines online state; min/max/avg use successful replies;
    jitter uses consecutive successful latencies; loss counts every probe.
    """
    summary = TargetSummary(samples_in_window=len(rows))
    if not rows:
        return summary

    last_ts, last_success, last_latency, last_error = rows[-1]
    summary.online = bool(last_success)
    summary.current_latency_ms = last_latency
    summary.last_check_ts = last_ts
    summary.last_error = last_error if not last_success else None

    successes = [success for _, success, _, _ in rows]
    for success in reversed(successes):
        if success:
            break
        summary.consecutive_failures += 1
    summary.packet_loss_pct = compute_packet_loss_percent(successes)
    summary.session_availability_pct = compute_availability_percent(successes)

    latencies = [latency for _, success, latency, _ in rows if success and latency is not None]
    if latencies:
        summary.latency_min_ms = round(min(latencies), 2)
        summary.latency_max_ms = round(max(latencies), 2)
        summary.latency_avg_ms = round(sum(latencies) / len(latencies), 2)
        summary.jitter_ms = compute_jitter_ms(latencies)
        summary.latency_p95_ms = percentile(latencies, 95.0)
    return summary
