import unittest
from datetime import datetime, timedelta, timezone

from somi.calendar.availability import busy_ranges, free_ranges
from somi.calendar.models import TimeRange


def at(hours):
    return datetime(2024, 1, 1, tzinfo=timezone.utc) + timedelta(hours=hours)


def span(start, end):
    return TimeRange(at(start), at(end))


class AvailabilityTests(unittest.TestCase):
    def test_busy_clips_sorts_and_merges_generator(self):
        spans = (span(6, 8), span(1, 3), span(2, 4), span(8, 12), span(-2, 1), span(10, 12))
        self.assertEqual(busy_ranges(span(0, 10), iter(spans)), (span(0, 4), span(6, 10)))

    def test_busy_excludes_clips_empty_at_window_edges(self):
        self.assertEqual(busy_ranges(span(0, 5), (span(-2, 0), span(5, 7))), ())

    def test_free_ranges_returns_maximal_gaps_and_filters(self):
        window, spans = span(0, 10), (span(2, 4), span(3, 5), span(6, 8))
        self.assertEqual(free_ranges(window, iter(spans)), (span(0, 2), span(5, 6), span(8, 10)))
        self.assertEqual(free_ranges(window, iter(spans), timedelta(hours=2)), (span(0, 2), span(8, 10)))

    def test_free_ranges_handles_no_busy_and_boundary_minimum(self):
        window = span(0, 5)
        self.assertEqual(free_ranges(window, iter(())), (window,))
        self.assertEqual(free_ranges(window, (), timedelta(hours=5)), (window,))
        self.assertEqual(free_ranges(window, (), timedelta(hours=6)), ())

    def test_free_ranges_returns_empty_when_busy_covers_window(self):
        window = span(0, 5)
        self.assertEqual(free_ranges(window, (span(-1, 2), span(2, 6))), ())

    def test_free_ranges_rejects_negative_minimum(self):
        with self.assertRaises(ValueError):
            free_ranges(span(0, 2), (), timedelta(seconds=-1))


if __name__ == "__main__":
    unittest.main()
