"""History downsampling keeps the full window, including the latest row."""
from app.services.history_sampling import sampled_row_numbers


def test_sampled_row_numbers_spans_window_and_includes_last():
    rows = sampled_row_numbers(25, 10)
    assert len(rows) == 10
    assert rows[0] == 1
    assert rows[-1] == 25
    assert rows == sorted(rows)


def test_sampled_row_numbers_returns_everything_when_window_fits():
    assert sampled_row_numbers(3, 10) == [1, 2, 3]
    assert sampled_row_numbers(0, 10) == []
