from datetime import date, timedelta
import importlib.util
import sys
import unittest
from unittest.mock import Mock, patch
from zoneinfo import ZoneInfo

from somi.calendar.models import Event, TimeRange
from somi.calendar.provider import CalendarReconnect
from somi.tools.weather.client import Place


@unittest.skipUnless(sys.platform == "win32" and importlib.util.find_spec("PySide6"),
                     "Windows desktop extra required")
class DesktopToolsTests(unittest.TestCase):
    def test_weather_loads_when_opened_and_discards_superseded_forecast(self):
        from somi import desktop_tools

        model = desktop_tools.DesktopTools()
        jobs = []
        model.requested.connect(lambda revision, job: jobs.append((revision, job)))
        model.selectSection("weather")
        self.assertFalse(jobs)
        model.setVisible(True)
        first, job = jobs[-1]
        self.assertEqual((job["day"], job["location"]), ("today", ""))
        model.fetchWeather("Portland, Oregon, US", "week")
        model.update(first, {"forecast": "Superseded result"})
        second, job = jobs[-1]
        self.assertEqual((job["day"], job["location"]), ("week", "Portland, Oregon, US"))
        self.assertEqual(model.forecast, "")
        model.update(second, {"location": "Portland, Oregon, US"})
        self.assertEqual(model.location, "Portland, Oregon, US")

    def test_calendar_uses_read_only_snapshot_and_displays_source_all_day_dates(self):
        from somi import desktop_tools

        today = date(2027, 1, 1)
        zone = ZoneInfo("Pacific/Auckland")
        event = Event(occurrence_id="synthetic", title="Local <event>", all_day=True,
                      when=TimeRange.days(today + timedelta(days=1), today + timedelta(days=3), zone))
        provider = Mock(zone=zone)
        provider.events.return_value = [event]
        with patch.object(desktop_tools, "GoogleCalendar", return_value=provider):
            result = desktop_tools.calendar_period(0, today)
            self.assertEqual(result["calendarState"], "connected")
            self.assertEqual(result["rows"], [
                {"title": "Local <event>", "timing": "Sat, Jan 02 – Sun, Jan 03 · All day"},
            ])
            provider.events.side_effect = CalendarReconnect
            result = desktop_tools.calendar_period(0, today)
            self.assertEqual(result["calendarState"], "reconnect")
            self.assertEqual(result["rows"], [])

    def test_month_grid_aligns_weekdays_and_marks_all_day_span(self):
        from somi import desktop_tools

        zone = ZoneInfo("UTC")
        provider = Mock(zone=zone)
        provider.events.return_value = [
            Event(occurrence_id="synthetic", title="Trip", all_day=True,
                  when=TimeRange.days(date(2027, 2, 27), date(2027, 3, 2), zone)),
        ]
        with patch.object(desktop_tools, "GoogleCalendar", return_value=provider):
            month = desktop_tools.calendar_period(1, date(2027, 1, 10), monthly=True)
        self.assertEqual(month["calendarRange"], "February 2027")
        self.assertEqual(len(month["monthDays"]), 28)
        self.assertEqual(month["monthDays"][0]["date"], "2027-02-01")
        self.assertEqual(month["monthDays"][-1]["count"], 1)
        self.assertEqual(month["rows"][0]["days"], ["2027-02-27", "2027-02-28"])

    def test_weather_respects_opt_in_and_reuses_its_client(self):
        from somi import desktop_tools

        worker = desktop_tools.ToolsWorker(Mock())
        home = Place("Oslo", "", "NO")
        weather = Mock(home=home, imperial=False, client=Mock(minutes=10))
        alternate = Mock(home=home, imperial=False, client=Mock(minutes=10))
        weather.client.read.return_value = ({}, 0, False)
        job = {"op": "weather", "location": "", "day": "today"}
        with (
            patch.object(desktop_tools.settings, "get", return_value="off"),
            patch.object(desktop_tools.Weather, "configured") as configured,
        ):
            self.assertIn("Enable weather", worker._forecast(job)["message"])
            configured.assert_not_called()
        with (
            patch.object(desktop_tools.settings, "get", return_value="local"),
            patch.object(desktop_tools.Weather, "configured", side_effect=[weather, alternate]),
            patch.object(desktop_tools, "desktop_forecast",
                         return_value={"forecast": "Synthetic forecast.", "weatherRows": [], "weatherHero": {}}),
        ):
            home_forecast = worker._forecast(job)
            self.assertEqual(home_forecast["forecast"], "Synthetic forecast.")
            self.assertTrue(home_forecast["homeForecast"])
            self.assertEqual(worker._forecast({**job, "location": "Paris, Île-de-France, FR",
                                               "day": "week"})["location"], "Paris, Île-de-France, FR")
        weather.client.read.assert_any_call(home, "now")
        weather.client.read.assert_called_with(Place("Paris", "Île-de-France", "FR"), "daily")
        alternate.client.read.assert_not_called()
