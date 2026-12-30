import unittest
from datetime import datetime, timezone

from somi.reminders.walltime import parse_when

MON = datetime(2025, 1, 6, 16, 0)  # Monday


class WalltimeTests(unittest.TestCase):
    def check(self, text, expected, days, now=MON):
        self.assertEqual(parse_when(text, now), (expected, days))

    def test_examples(self):
        self.check("at 5 PM", datetime(2025, 1, 6, 17), 0)
        self.check("tomorrow at 9:30 a.m.", datetime(2025, 1, 7, 9, 30), 0)
        self.check("at 9 am tomorrow", datetime(2025, 1, 7, 9), 0)
        self.check("today at noon", datetime(2025, 1, 6, 12), 0, datetime(2025, 1, 6, 11))
        self.check("every day at 8 AM", datetime(2025, 1, 7, 8), 1)
        self.check("every Monday at 18:30", datetime(2025, 1, 6, 18, 30), 7)
        self.check("Monday at 7 pm", datetime(2025, 1, 6, 19), 0)

    def test_weekly_respects_weekday(self):
        self.check("every Friday at noon", datetime(2025, 1, 10, 12), 7)
        self.check("every Monday at noon", datetime(2025, 1, 13, 12), 7)

    def test_next_future_occurrence(self):
        self.check("at 5 PM", datetime(2025, 1, 7, 17), 0, datetime(2025, 1, 6, 17))
        self.check("at 5 PM", datetime(2025, 1, 6, 17), 0, datetime(2025, 1, 6, 16, 59, 59))
        self.check("every day at 8 AM", datetime(2025, 1, 7, 8), 1, datetime(2025, 1, 6, 8))
        self.check("Monday at 7 pm", datetime(2025, 1, 13, 19), 0, datetime(2025, 1, 6, 19))

    def test_explicit_today_must_be_future(self):
        for now in (datetime(2025, 1, 6, 12), datetime(2025, 1, 6, 13)):
            with self.assertRaises(ValueError):
                parse_when("today at noon", now)

    def test_invalid_and_ambiguous(self):
        bad = ("at 5", "tomorrow at 9", "at 9:30", "", "every Monday", "at 25:00", "at 13 pm")
        for text in bad:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    parse_when(text, MON)
        with self.assertRaises(ValueError):
            parse_when("today at noon", MON.replace(tzinfo=timezone.utc))
        with self.assertRaises(ValueError):
            parse_when(None, MON)


if __name__ == "__main__":
    unittest.main()
