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
    def test_calendar_uses_read_only_snapshot_and_displays_source_all_day_dates(self):
        from somi import desktop_tools

        today = date(2027, 1, 1)
        zone = ZoneInfo("Pacific/Auckland")
        event = Event(occurrence_id="synthetic", title="Local <event>", all_day=True,
                      when=TimeRange.days(today + timedelta(days=1), today + timedelta(days=3), zone))
        provider = Mock(zone=zone)
        provider.events.return_value = [event]
        with patch.object(desktop_tools, "GoogleCalendar", return_value=provider):
            result = desktop_tools.calendar_week(0, today)
            self.assertEqual(result["calendarState"], "connected")
            self.assertEqual(result["rows"], [
                {"title": "Local <event>", "timing": "Sat, Jan 02 – Sun, Jan 03 · All day"},
            ])
            provider.events.side_effect = CalendarReconnect
            result = desktop_tools.calendar_week(0, today)
            self.assertEqual(result["calendarState"], "reconnect")
            self.assertEqual(result["rows"], [])

    def test_weather_respects_opt_in_and_reuses_its_client(self):
        from somi import desktop_tools

        worker = desktop_tools.ToolsWorker(Mock())
        home = Place("Oslo", "", "NO")
        weather = Mock(home=home, imperial=False, client=Mock(minutes=10))
        alternate = Mock(home=home, imperial=False, client=Mock(minutes=10))
        weather.lookup.return_value = "Synthetic forecast."
        job = {"op": "weather", "city": "", "region": "", "country": "", "day": "today"}
        with (
            patch.object(desktop_tools.settings, "get", return_value="off"),
            patch.object(desktop_tools.Weather, "configured") as configured,
        ):
            self.assertIn("Enable weather", worker._forecast(job)["message"])
            configured.assert_not_called()
        with (
            patch.object(desktop_tools.settings, "get", return_value="local"),
            patch.object(desktop_tools.Weather, "configured", side_effect=[weather, alternate]),
        ):
            self.assertEqual(worker._forecast(job)["forecast"], "Synthetic forecast.")
            place = {"city": "Paris", "country": "FR"}
            self.assertEqual(worker._forecast({**job, **place})["location"], "Paris, FR")
        weather.lookup.assert_any_call(home, day="today")
        weather.lookup.assert_called_with(Place("Paris", "", "FR"), day="today")
        alternate.lookup.assert_not_called()
