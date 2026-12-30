from datetime import UTC, datetime
from unittest import TestCase
from unittest.mock import Mock
from zoneinfo import ZoneInfo

from somi.calendar import CalendarManager, Event, TimeRange
from somi.calendar.answers import answer
from somi.calendar.queries import parse

NOW = datetime(2026, 3, 6, 15, 22, 30, tzinfo=UTC)  # Friday, 10:22 in New York.
NY = ZoneInfo("America/New_York")


def event(name, start, end, **flags):
    when = TimeRange(datetime.fromisoformat(start), datetime.fromisoformat(end))
    return Event(occurrence_id=name, title=name, when=when, **flags)


class AnswerTests(TestCase):
    def setUp(self):
        self.source = Mock()
        self.source.events.return_value = []

    def ask(self, text, *events):
        self.source.events.return_value = events
        return answer(parse(text), CalendarManager(self.source), now=NOW, zone=NY)

    def test_next_excludes_current_and_looks_beyond_today(self):
        ongoing = event("Breakfast", "2026-03-06T14:00Z", "2026-03-06T16:00Z")
        future = event("Yoga", "2026-03-09T13:00Z", "2026-03-09T14:00Z")
        result = self.ask("When's my next appointment?", ongoing, future)
        self.assertIn("Monday, March 9, at 9:00 AM, Yoga", result)
        self.assertNotIn("Breakfast", result)

    def test_all_day_and_short_title(self):
        item = event("Day off https://private.example", "2026-03-08T05:00Z",
                     "2026-03-09T04:00Z", all_day=True)
        result = self.ask("What's on my calendar Sunday?", item)
        self.assertIn("all day, Day off", result)
        self.assertNotIn("private", result)
        self.assertEqual(self.source.events.call_args.args[0], item.when)

    def test_partial_availability_omits_titles(self):
        item = event("Private", "2026-03-07T18:00Z", "2026-03-07T20:00Z")
        result = self.ask("Am I free tomorrow afternoon?", item)
        self.assertIn("12:00 PM to 1:00 PM", result)
        self.assertIn("3:00 PM to 6:00 PM", result)
        self.assertNotIn("Private", result)

    def test_slot_starts_after_now_and_never_bridges_nights(self):
        self.assertIn("10:23 AM to 11:23 AM", self.ask("Find me a free hour this week"))
        item = event("Busy", "2026-03-06T16:00Z", "2026-03-06T21:30Z")
        result = self.ask("Find me a free hour this week", item)
        self.assertIn("Saturday, March 7 from 9:00 AM to 10:00 AM", result)
        self.assertIn("couldn't", self.ask("Find me a free hour today", item))

    def test_no_events_vs_failed_read(self):
        self.assertIn("no matching events", self.ask("Show my appointments today"))
        self.source.events.side_effect = OSError("secret")
        result = self.ask("Am I free tomorrow?")
        self.assertIn("couldn't check", result)
        self.assertNotIn("secret", result)

    def test_past_period_avoids_network(self):
        self.assertIn("passed", self.ask("Am I free this Monday?"))
        self.source.events.assert_not_called()
