from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import Mock, patch

from somi.tools.weather import Weather, Place, describe
from somi.tools.weather.forecast import desktop_forecast


class ForecastTests(unittest.TestCase):
    def setUp(self):
        # Friday in UTC, already Saturday in Tokyo.
        self.now = datetime(2026, 1, 2, 16, tzinfo=timezone.utc)
        self.data = {
            "timezone": "Asia/Tokyo",
            "current": {"time": "2026-01-03T01:00", "temperature_2m": -1,
                        "apparent_temperature": -4, "weather_code": 71, "wind_speed_10m": 16},
            "daily": {"time": ["2026-01-02", "2026-01-03", "2026-01-04"],
                      "weather_code": [3, 61, 0], "temperature_2m_min": [1, 2, 3],
                      "temperature_2m_max": [5, 6, 7], "precipitation_probability_max": [10, 80, 0],
                      "sunset": ["", "2026-01-03T16:30", ""], "uv_index_max": [1, 2, 3]},
            "hourly": {"time": ["2026-01-03T00:00", "2026-01-03T01:00", "2026-01-04T00:00"],
                       "temperature_2m": [0, 10, 20], "precipitation_probability": [0, 30, 40],
                       "weather_code": [1, 2, 3], "wind_speed_10m": [0, 16, 32]},
        }

    def forecast(self, day, detail, imperial=False):
        return describe(self.data, day, detail, imperial, self.now)

    def test_current_units(self):
        self.assertIn("-1 degree Celsius", self.forecast("now", "summary"))
        self.assertIn("25 degrees Fahrenheit", self.forecast("now", "summary", True))
        self.assertIn("10 miles per hour", self.forecast("now", "wind", True))

    def test_calendar_instant_uses_home_zone_and_exact_date(self):
        def at(value):
            return describe(self.data, "now", "summary", False, self.now, at=datetime.fromisoformat(value))
        self.assertIn("Saturday at 1 AM", at("2026-01-02T16:30Z"))
        self.assertIn("outside", at("2026-01-09T16:30Z"))
        self.assertIn("passed", at("2026-01-02T14:00Z"))

    def test_destination_dates_across_midnight(self):
        weekend = self.forecast("weekend", "summary")
        self.assertIn("Saturday", weekend)
        self.assertIn("Sunday", weekend)
        self.assertNotIn("Friday", weekend)
        self.assertIn("80 percent", weekend)
        self.assertIn("4:30 PM", self.forecast("today", "sunset"))
        self.assertIn("3", self.forecast("tomorrow", "uv"))
        self.assertEqual(self.forecast("sunday", "summary"), self.forecast("tomorrow", "summary"))

    def test_hourly_excludes_past_and_unrequested_days(self):
        day, = self.forecast("today", "hourly", True)
        hour, = day["hours"]
        self.assertEqual((hour["hour"], hour["degrees"], hour["precipitation_percent"]), (1, 50, 30))

    def test_desktop_today_starts_with_now_and_week_has_seven_local_days(self):
        today = desktop_forecast(self.data, False, "today", self.now)
        self.assertIn("-1 degree Celsius", today["forecast"])
        self.assertIn("High 6°C · Low 2°C · 80% precipitation", today["weatherHero"]["detail"])
        self.assertEqual(today["weatherHero"]["icon"], "snow")
        self.assertEqual(today["weatherRows"][0]["title"], "1:00 AM")
        self.assertEqual(today["weatherRows"][0]["icon"], "partly-night")
        self.assertIn("30% precipitation", today["weatherRows"][0]["detail"])
        daily = self.data["daily"]
        for offset in range(4, 9):
            daily["time"].append((self.now.date() + timedelta(days=offset - 1)).isoformat())
            for key in ("weather_code", "temperature_2m_min", "temperature_2m_max",
                        "precipitation_probability_max"):
                daily[key].append(daily[key][-1])
        week = desktop_forecast(self.data, True, "week", self.now)
        rows = week["weatherRows"]
        self.assertEqual(len(rows), 7)
        self.assertEqual((week["weatherHero"]["low"], week["weatherHero"]["high"]), (36, 45))
        self.assertEqual(rows[0]["title"], "Today")
        self.assertIn("High 43°F", rows[0]["detail"])
        self.assertIn("No precipitation forecast", rows[1]["detail"])

    def test_missing_location_stale_and_invalid_data(self):
        service = Weather(Mock(), None, False)
        self.assertIn("Which city", service.lookup(None))
        service.client.read.assert_not_called()
        city = Place("Tokyo")
        service.client.read.return_value = (self.data, 721, True)
        with patch("somi.tools.weather.describe", return_value="Sunny."):
            self.assertIn("12 minutes old", service.lookup(city))
        service.client.read.return_value = ({}, 0, False)
        self.assertIn("couldn't", service.lookup(city))
        service.client.read.side_effect = OSError("private")
        self.assertNotIn("private", service.lookup(city))

    def test_config_defaults_and_override(self):
        values = dict(enabled="true", city="Portland", region="Oregon", country="US",
                      units="default", cache_minutes="15")
        with patch("somi.settings.get", side_effect=lambda _, key: values[key]):
            service = Weather.configured()
            self.assertTrue(service.imperial)
            self.assertEqual(service.client.minutes, 15)
            values["units"] = "metric"
            self.assertFalse(Weather.configured().imperial)
            values["cache_minutes"] = "0"
            with self.assertRaises(ValueError):
                Weather.configured()
