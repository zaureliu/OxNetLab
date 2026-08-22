"""Jitter, packet loss and window summary math."""
from app.services.stats_service import (
    compute_jitter_ms,
    compute_packet_loss_percent,
    summarize_ping_window,
)


def test_jitter_constant_series_is_zero():
    assert compute_jitter_ms([10.0, 10.0, 10.0]) == 0.0


def test_jitter_known_sequence():
    # |12-10|=2, |9-12|=3 -> mean 2.5
    assert compute_jitter_ms([10.0, 12.0, 9.0]) == 2.5


def test_jitter_requires_two_samples():
    assert compute_jitter_ms([5.0]) == 0.0
    assert compute_jitter_ms([]) == 0.0


def test_packet_loss_percentages():
    assert compute_packet_loss_percent([]) == 0.0
    assert compute_packet_loss_percent([True, True, True]) == 0.0
    assert compute_packet_loss_percent([True, False]) == 50.0
    assert compute_packet_loss_percent([False] * 4) == 100.0
    # 1 failure in 3 -> 33.33%
    assert compute_packet_loss_percent([True, True, False]) == 33.33


def test_summarize_window_full_picture():
    rows = [
        (1000.0, True, 20.0, None),
        (1010.0, True, 30.0, None),
        (1020.0, False, None, "request timed out"),
        (1030.0, True, 10.0, None),
    ]
    summary = summarize_ping_window(rows)
    assert summary.samples_in_window == 4
    assert summary.online is True
    assert summary.current_latency_ms == 10.0
    assert summary.latency_min_ms == 10.0
    assert summary.latency_max_ms == 30.0
    assert summary.latency_avg_ms == 20.0
    # latencies [20, 30, 10] -> deltas 10 and 20 -> jitter 15
    assert summary.jitter_ms == 15.0
    assert summary.packet_loss_pct == 25.0
    assert summary.last_error is None
    assert summary.last_check_ts == 1030.0


def test_summarize_offline_reports_error():
    rows = [
        (1000.0, True, 20.0, None),
        (1010.0, False, None, "esgotado o tempo limite"),
    ]
    summary = summarize_ping_window(rows)
    assert summary.online is False
    assert summary.last_error == "esgotado o tempo limite"
    assert summary.packet_loss_pct == 50.0
    assert summary.jitter_ms == 0.0


def test_summarize_empty_window():
    summary = summarize_ping_window([])
    assert summary.online is None
    assert summary.samples_in_window == 0
