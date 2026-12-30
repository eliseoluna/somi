import unittest
from dataclasses import FrozenInstanceError
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from somi.calendar.models import TimeRange

UTC = timezone.utc
NY = ZoneInfo("America/New_York")


def utc(*args):
    return datetime(*args, tzinfo=UTC)


class TimeRangeTests(unittest.TestCase):
    def test_utc_conversion_and_frozen(self):
        r = TimeRange(datetime(2023, 7, 4, 12, tzinfo=NY),
                      datetime(2023, 7, 4, 13, tzinfo=NY))
        self.assertEqual((r.start, r.end), (utc(2023, 7, 4, 16), utc(2023, 7, 4, 17)))
        self.assertIs(r.start.tzinfo, UTC)
        self.assertIs(r.end.tzinfo, UTC)
        with self.assertRaises(FrozenInstanceError):
            r.start = utc(2023, 7, 4, 17)

    def test_spring_forward_23_hours(self):
        r = TimeRange.days(date(2023, 3, 12), date(2023, 3, 13), NY)
        self.assertEqual((r.start, r.end), (utc(2023, 3, 12, 5), utc(2023, 3, 13, 4)))
        self.assertEqual(r.end - r.start, timedelta(hours=23))

    def test_fall_back_25_hours_and_fold_order(self):
        r = TimeRange.days(date(2023, 11, 5), date(2023, 11, 6), NY)
        self.assertEqual(r.end - r.start, timedelta(hours=25))
        whole = TimeRange.days(date(2023, 11, 4), date(2023, 11, 7), NY)
        self.assertEqual(whole.end - whole.start, timedelta(hours=73))

    def test_fold_aware_conversion(self):
        a = datetime(2023, 11, 5, 1, 30, tzinfo=NY, fold=0)
        b = datetime(2023, 11, 5, 1, 30, tzinfo=NY, fold=1)
        r = TimeRange(a, b)
        self.assertEqual((r.start, r.end),
                         (utc(2023, 11, 5, 5, 30), utc(2023, 11, 5, 6, 30)))

    def test_non_hour_offset_midnight(self):
        zone = ZoneInfo("Asia/Kathmandu")
        r = TimeRange.days(date(2024, 1, 15), date(2024, 1, 16), zone)
        self.assertEqual((r.start, r.end),
                         (utc(2024, 1, 14, 18, 15), utc(2024, 1, 15, 18, 15)))
        self.assertEqual(r.end - r.start, timedelta(hours=24))

    def test_validation(self):
        aware, naive = utc(2024, 1, 1), datetime(2024, 1, 1)
        later = utc(2024, 1, 1, 1)
        cases = ((naive, aware), (aware, naive), (aware, aware), (later, aware))
        for start, end in cases:
            with self.assertRaises(ValueError):
                TimeRange(start, end)
