import unittest

from somi.reminders.duration import format_duration, parse_duration


class DurationTests(unittest.TestCase):
    def test_parse_examples(self):
        for text, expected in {
            "5 minutes": 300, "twenty-five minutes": 1500,
            "one hour and ten minutes": 4200, "30 seconds": 30,
            "2 days": 172800, "a minute": 60, "1.5 hours": 5400,
        }.items():
            self.assertEqual(parse_duration(text), expected)

    def test_parse_compound_and_cap(self):
        for text, expected in {
            "1 day 2 hours 3 minutes 4 seconds": 93784, "365 days": 31536000,
            "An Hour": 3600, "one hour ten minutes": 4200,
        }.items():
            self.assertEqual(parse_duration(text), expected)

    def test_parse_rejects_invalid(self):
        for text in ("", "5 weeks", "1.5 seconds", "0 seconds", "-1 minute",
                     "1 hour 2 hours", "366 days", "1 hour and", "5"):
            with self.assertRaises(ValueError):
                parse_duration(text)

    def test_format_and_validation(self):
        for seconds, expected in {
            0: "0 seconds", 60: "1 minute", 90: "1 minute 30 seconds",
            3661: "1 hour 1 minute 1 second", 172800: "2 days",
            31536000: "365 days",
        }.items():
            self.assertEqual(format_duration(seconds), expected)
        for value in (5, 60, 90, 3661, 172800, 31536000):
            self.assertEqual(parse_duration(format_duration(value)), value)
        for value in (-1, 31536001, 1.5, True):
            with self.assertRaises(ValueError):
                format_duration(value)


if __name__ == "__main__":
    unittest.main()
