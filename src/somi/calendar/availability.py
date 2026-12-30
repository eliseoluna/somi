from collections.abc import Iterable
from datetime import timedelta

from .models import TimeRange


def busy_ranges(
    window: TimeRange, intervals: Iterable[TimeRange]
) -> tuple[TimeRange, ...]:
    clipped: list[TimeRange] = []
    for interval in intervals:
        start = max(window.start, interval.start)
        end = min(window.end, interval.end)
        if start < end:
            clipped.append(TimeRange(start, end))
    clipped.sort(key=lambda span: span.start)
    merged: list[TimeRange] = []
    for span in clipped:
        if merged and span.start <= merged[-1].end:
            if span.end > merged[-1].end:
                merged[-1] = TimeRange(merged[-1].start, span.end)
        else:
            merged.append(span)
    return tuple(merged)


def free_ranges(
    window: TimeRange,
    intervals: Iterable[TimeRange],
    minimum: timedelta = timedelta(0),
) -> tuple[TimeRange, ...]:
    if minimum < timedelta(0):
        raise ValueError("minimum must be non-negative")
    gaps: list[TimeRange] = []
    cursor = window.start
    for busy in busy_ranges(window, intervals):
        if busy.start > cursor and busy.start - cursor >= minimum:
            gaps.append(TimeRange(cursor, busy.start))
        cursor = busy.end
    if cursor < window.end and window.end - cursor >= minimum:
        gaps.append(TimeRange(cursor, window.end))
    return tuple(gaps)
