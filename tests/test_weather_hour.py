import unittest
from datetime import datetime

from somi.tools.weather.hour import render_hour


class RenderHourTests(unittest.TestCase):
    def assert_parts(self, text, *parts):
        for part in parts:
            self.assertIn(part, text)

    def test_friday_afternoon_celsius_and_rounding(self):
        row = {"conditions": "Passing showers", "degrees": 14, "precipitation_percent": 37.6}
        out = render_hour(row, datetime(2024, 6, 7, 15, 0).astimezone(), False)
        self.assert_parts(out, "Friday", "3", "PM", "Passing showers", "14", "38")
        self.assertTrue("°C" in out or "Celsius" in out)
        self.assertNotIn("15", out)
        self.assertNotIn("37.6", out)

    def test_noon_fahrenheit_and_midnight_celsius(self):
        noon_row = {"conditions": "Bright skies", "degrees": 72, "precipitation_percent": 10.6}
        noon = render_hour(noon_row, datetime(2024, 6, 8, 12, 0).astimezone(), True)
        self.assert_parts(noon, "Saturday", "12", "PM", "Bright skies", "72", "11")
        self.assertTrue("°F" in noon or "Fahrenheit" in noon)
        self.assertNotIn("AM", noon)
        night_row = {"conditions": "Dense fog", "degrees": 7, "precipitation_percent": 24.6}
        night = render_hour(night_row, datetime(2024, 6, 9, 0, 0).astimezone(), False)
        self.assert_parts(night, "Sunday", "12", "AM", "Dense fog", "7", "25")
        self.assertTrue("°C" in night or "Celsius" in night)
        self.assertNotIn("PM", night)


if __name__ == "__main__":
    unittest.main()
