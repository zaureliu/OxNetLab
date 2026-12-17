"""Evenly spaced row selection for bounded history responses."""


def sampled_row_numbers(total_rows: int, max_points: int) -> list[int]:
    """Return 1-based row numbers spanning the whole window.

    The first and last rows are always included, so a downsampled history
    still ends at the most recent sample instead of stopping early. When
    the window already fits, every row number is returned.
    """
    if total_rows <= 0 or max_points <= 0:
        return []
    if total_rows <= max_points:
        return list(range(1, total_rows + 1))
    if max_points == 1:
        return [total_rows]
    return [
        round(index * (total_rows - 1) / (max_points - 1)) + 1
        for index in range(max_points)
    ]
