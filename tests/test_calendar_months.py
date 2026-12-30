import unittest
from datetime import date

from somi.calendar.answers import _dates


class TestDates(unittest.TestCase):
    def test_this_month(self):
        cases = [
            (date(2024, 2, 10), date(2024, 2, 10), 20),  # leap February
            (date(2023, 2, 10), date(2023, 2, 10), 19),  # non-leap February
            (date(2024, 1, 31), date(2024, 1, 31), 1),  # last day
            (date(2024, 12, 31), date(2024, 12, 31), 1),  # December last day
        ]
        for today, start, days in cases:
            with self.subTest(today=today):
                self.assertEqual(_dates("this month", today), (start, days))

    def test_next_month(self):
        cases = [
            (date(2024, 1, 31), date(2024, 2, 1), 29),  # leap February
            (date(2023, 1, 31), date(2023, 2, 1), 28),  # non-leap February
            (date(2024, 11, 30), date(2024, 12, 1), 31),  # last day
            (date(2024, 12, 31), date(2025, 1, 1), 31),  # December rollover
        ]
        for today, start, days in cases:
            with self.subTest(today=today):
                self.assertEqual(_dates("next month", today), (start, days))


if __name__ == "__main__":
    unittest.main()
