import unittest

from somi.tools.weather.responses import current, daily


class CurrentTests(unittest.TestCase):
    def test_metric_no_apparent_temp_below_two_degrees(self):
        text = current("Partly cloudy", 20.4, 21.9, False)
        self.assertIn("20 degrees Celsius", text)
        self.assertIn("partly cloudy", text)
        self.assertNotIn("feels like", text)

    def test_metric_includes_apparent_temp_at_two_degrees(self):
        text = current("Clear", 10, 12, False)
        self.assertIn("It feels like 12 degrees Celsius.", text)

    def test_imperial_rounds_both_temperatures(self):
        text = current("Rain", 20.4, 22.6, True)
        self.assertIn("69 degrees Fahrenheit", text)
        self.assertIn("73 degrees Fahrenheit", text)
        self.assertNotIn("Celsius", text)

    def test_empty_summary_is_omitted(self):
        self.assertEqual(current("", 20, 20, False), "It's currently 20 degrees Celsius.")


class DailyTests(unittest.TestCase):
    def test_metric_high_low_and_peak_precipitation_chance(self):
        text = daily("monday", "Partly cloudy", 12.4, 21.6, 30, False)
        self.assertTrue(text.startswith("Monday will be partly cloudy, with a high of 22"))
        self.assertIn("a low of 12 degrees Celsius", text)
        self.assertIn("chance of precipitation peaks at 30 percent", text)
        self.assertNotIn("rain", text.lower())

    def test_imperial_conversion_and_zero_chance(self):
        text = daily("Tuesday", "Sunny", 10, 20, 0, True)
        self.assertIn("68 degrees Fahrenheit", text)
        self.assertIn("50 degrees Fahrenheit", text)
        self.assertIn("peaks at 0 percent", text)
        self.assertNotIn("Celsius", text)

    def test_empty_summary_and_day_defaults(self):
        text = daily("", "", -40, -35, 50, False)
        self.assertTrue(text.startswith("Today will have a high of -35 degrees Celsius"))
        self.assertIn("a low of -40 degrees Celsius", text)


if __name__ == "__main__":
    unittest.main()
