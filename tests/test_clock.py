"""Focused tests for clock.py."""

import unittest
from datetime import date, datetime, timedelta, timezone

from somi.tools.clock import current_time, days_until

UTC = timezone.utc

_WEEKDAYS = (
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
    "Saturday",
    "Sunday",
)
_MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def _format_expected(local: datetime) -> str:
    hour = local.hour % 12 or 12
    meridiem = "AM" if local.hour < 12 else "PM"
    return (
        f"{_WEEKDAYS[local.weekday()]}, {_MONTHS[local.month - 1]} "
        f"{local.day}, {local.year} at {hour}:{local.minute:02d} {meridiem}"
    )


class LocalClockTests(unittest.TestCase):
    def test_empty_zone_uses_system_local(self):
        fixed = datetime(2024, 6, 15, 12, 34, tzinfo=UTC)
        local = fixed.astimezone()
        today = local.date()

        self.assertEqual(current_time(now=fixed), _format_expected(local))
        self.assertEqual(current_time("", now=fixed), _format_expected(local))
        self.assertEqual(days_until(today.isoformat(), now=fixed), 0)
        self.assertEqual(
            days_until((today + timedelta(days=1)).isoformat(), now=fixed), 1
        )
        self.assertEqual(
            days_until((today - timedelta(days=1)).isoformat(), now=fixed), -1
        )


class ValidationTests(unittest.TestCase):
    def test_strict_date_parsing(self):
        fixed_now = datetime(2024, 6, 15, 12, 0, tzinfo=UTC)
        invalid_dates = (
            "",
            "2024-2-03",
            "2024-02-3",
            "20240203",
            "2024/02/03",
            "2024-02-03T00:00:00",
            "2024-02-03 ",
            " 2024-02-03",
            "2024-02-03\n",
            "2024-02-30",
            "2023-02-29",
            "2024-13-01",
            "2024-00-01",
            "2024-01-00",
            "0000-01-01",
            "10000-01-01",
            "２０２４-０２-０３",
            "٢٠٢٤-٠٢-٠٣",
            None,
            20240203,
            date(2024, 2, 3),
            b"2024-02-03",
        )
        for value in invalid_dates:
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "^invalid date$"):
                    days_until(value, zone="", now=fixed_now)

    def test_invalid_zone_names_raise_generic_value_error(self):
        fixed_now = datetime(2024, 6, 15, 12, 0, tzinfo=UTC)
        invalid_zones = (
            None,
            0,
            b"UTC",
            object(),
            "../UTC",
            "America/../UTC",
            "/UTC",
            "UTC/",
            "/etc/localtime",
            "America//New_York",
            "America/./New_York",
            "America\\New_York",
            "C:/Windows/System32",
            "C:\\Windows\\System32",
            " UTC",
            "UTC ",
            "UTC\n",
            "Not/AZone",
            "UTC;drop",
            "UTC\x00",
        )
        for zone in invalid_zones:
            with self.subTest(zone=zone):
                with self.assertRaisesRegex(ValueError, "^invalid zone$"):
                    current_time(zone, now=fixed_now)
                with self.assertRaisesRegex(ValueError, "^invalid zone$"):
                    days_until("2024-06-15", zone, now=fixed_now)

    def test_invalid_now_values(self):
        invalid_nows = (
            "2024-06-15",
            date(2024, 6, 15),
            123,
            datetime(2024, 6, 15, 12, 0),
        )
        for now in invalid_nows:
            with self.subTest(now=now):
                with self.assertRaisesRegex(ValueError, "^invalid now$"):
                    current_time(now=now)
                with self.assertRaisesRegex(ValueError, "^invalid now$"):
                    days_until("2024-06-16", now=now)


class CurrentTimeIANATests(unittest.TestCase):
    def test_uses_requested_zone(self):
        instant = datetime(2024, 7, 4, 15, 30, tzinfo=UTC)
        self.assertEqual(
            current_time("America/New_York", now=instant),
            "Thursday, July 4, 2024 at 11:30 AM",
        )
        self.assertEqual(
            current_time("Asia/Tokyo", now=instant),
            "Friday, July 5, 2024 at 12:30 AM",
        )

    def test_12_hour_and_calendar_boundaries(self):
        cases = (
            (
                datetime(2024, 1, 1, 0, 0, tzinfo=UTC),
                "Monday, January 1, 2024 at 12:00 AM",
            ),
            (
                datetime(2024, 1, 15, 12, 5, tzinfo=UTC),
                "Monday, January 15, 2024 at 12:05 PM",
            ),
            (
                datetime(2024, 2, 29, 0, 7, tzinfo=UTC),
                "Thursday, February 29, 2024 at 12:07 AM",
            ),
            (
                datetime(2024, 12, 31, 23, 59, tzinfo=UTC),
                "Tuesday, December 31, 2024 at 11:59 PM",
            ),
        )
        for instant, expected in cases:
            with self.subTest(instant=instant):
                self.assertEqual(current_time("UTC", now=instant), expected)

    def test_spring_forward_skips_missing_hour(self):
        before = datetime(2024, 3, 10, 6, 59, tzinfo=UTC)
        after = datetime(2024, 3, 10, 7, 0, tzinfo=UTC)
        self.assertEqual(
            current_time("America/New_York", now=before),
            "Sunday, March 10, 2024 at 1:59 AM",
        )
        self.assertEqual(
            current_time("America/New_York", now=after),
            "Sunday, March 10, 2024 at 3:00 AM",
        )

    def test_fall_back_repeats_hour(self):
        first = datetime(2024, 11, 3, 5, 30, tzinfo=UTC)
        second = datetime(2024, 11, 3, 6, 30, tzinfo=UTC)
        later = datetime(2024, 11, 3, 7, 0, tzinfo=UTC)
        repeated = "Sunday, November 3, 2024 at 1:30 AM"
        self.assertEqual(current_time("America/New_York", now=first), repeated)
        self.assertEqual(current_time("America/New_York", now=second), repeated)
        self.assertEqual(
            current_time("America/New_York", now=later),
            "Sunday, November 3, 2024 at 2:00 AM",
        )


class DaysUntilIANATests(unittest.TestCase):
    def test_signed_calendar_difference(self):
        instant = datetime(2024, 1, 15, 12, 0, tzinfo=UTC)
        self.assertEqual(days_until("2024-01-20", "UTC", now=instant), 5)
        self.assertEqual(days_until("2024-01-10", "UTC", now=instant), -5)
        self.assertEqual(days_until("2024-01-15", "UTC", now=instant), 0)

    def test_local_midnight_year_boundary(self):
        before_midnight = datetime(2024, 12, 31, 14, 59, tzinfo=UTC)
        at_midnight = datetime(2024, 12, 31, 15, 0, tzinfo=UTC)

        self.assertEqual(
            days_until("2025-01-01", "Asia/Tokyo", now=before_midnight), 1
        )
        self.assertEqual(
            days_until("2025-01-01", "Asia/Tokyo", now=at_midnight), 0
        )
        self.assertEqual(
            days_until("2024-12-31", "Asia/Tokyo", now=at_midnight), -1
        )

    def test_spring_forward_calendar_days(self):
        # 23-hour local day: 00:00 EST through the spring transition.
        start_of_day = datetime(2024, 3, 10, 5, 0, tzinfo=UTC)
        before_day = datetime(2024, 3, 10, 4, 30, tzinfo=UTC)
        after_transition = datetime(2024, 3, 10, 7, 30, tzinfo=UTC)

        self.assertEqual(
            days_until("2024-03-10", "America/New_York", now=before_day), 1
        )
        self.assertEqual(
            days_until("2024-03-11", "America/New_York", now=start_of_day), 1
        )
        self.assertEqual(
            days_until("2024-03-11", "America/New_York", now=after_transition),
            1,
        )
        self.assertEqual(
            days_until("2024-03-10", "America/New_York", now=after_transition),
            0,
        )

    def test_fall_back_calendar_days(self):
        # 25-hour local day, including the repeated 01:00-02:00 hour.
        start_of_day = datetime(2024, 11, 3, 4, 30, tzinfo=UTC)
        late_same_day = datetime(2024, 11, 4, 4, 30, tzinfo=UTC)
        next_day = datetime(2024, 11, 4, 5, 0, tzinfo=UTC)

        self.assertEqual(
            days_until("2024-11-04", "America/New_York", now=start_of_day), 1
        )
        self.assertEqual(
            days_until("2024-11-04", "America/New_York", now=late_same_day), 1
        )
        self.assertEqual(
            days_until("2024-11-04", "America/New_York", now=next_day), 0
        )
        self.assertEqual(
            days_until("2024-11-05", "America/New_York", now=next_day), 1
        )

    def test_leap_day_and_month_boundaries(self):
        self.assertEqual(
            days_until(
                "2024-03-01",
                "UTC",
                now=datetime(2024, 2, 28, 12, 0, tzinfo=UTC),
            ),
            2,
        )
        self.assertEqual(
            days_until(
                "2024-03-01",
                "UTC",
                now=datetime(2024, 2, 29, 23, 59, tzinfo=UTC),
            ),
            1,
        )
        self.assertEqual(
            days_until(
                "2023-03-01",
                "UTC",
                now=datetime(2023, 2, 28, 12, 0, tzinfo=UTC),
            ),
            1,
        )
        self.assertEqual(
            days_until(
                "2024-02-28",
                "UTC",
                now=datetime(2024, 3, 1, 0, 0, tzinfo=UTC),
            ),
            -2,
        )
        self.assertEqual(
            days_until(
                "2024-05-01",
                "UTC",
                now=datetime(2024, 4, 30, 23, 59, tzinfo=UTC),
            ),
            1,
        )

    def test_year_and_supported_range_boundaries(self):
        instant = datetime(2024, 12, 31, 23, 59, 59, tzinfo=UTC)
        self.assertEqual(days_until("2025-01-01", "UTC", now=instant), 1)
        self.assertEqual(days_until("2024-12-31", "UTC", now=instant), 0)
        self.assertEqual(
            days_until(
                "9999-12-31", "UTC", now=datetime(1, 1, 1, tzinfo=UTC)
            ),
            3652058,
        )
        self.assertEqual(
            days_until(
                "0001-01-01",
                "UTC",
                now=datetime(9999, 12, 31, 23, 59, tzinfo=UTC),
            ),
            -3652058,
        )


if __name__ == "__main__":
    unittest.main()
