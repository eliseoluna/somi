import unittest
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from somi.calendar import CalendarManager, CalendarUnavailable, Event, TimeRange


def span(start, end):
    base = datetime(2026, 3, 8, tzinfo=UTC)
    return TimeRange(base + timedelta(hours=start), base + timedelta(hours=end))


class Source:
    def __init__(self, *events):
        self.items = events
        self.requests = []

    def events(self, window):
        self.requests.append(window)
        yield from self.items


class CalendarManagerTests(unittest.TestCase):
    def test_recurring_instances_and_exceptions(self):
        first = Event(occurrence_id="a", series_id="weekly", when=span(9, 10))
        skipped = Event(occurrence_id="b", series_id="weekly", when=span(177, 178),
                        cancelled=True)
        moved = Event(occurrence_id="c", series_id="weekly", when=span(348, 349))
        source = Source(moved, skipped, first, first)
        window = span(0, 400)
        schedule = CalendarManager(source).schedule(window)
        self.assertEqual(schedule.events, (first, moved))
        self.assertEqual(schedule.busy(), (first.when, moved.when))
        self.assertEqual(schedule.free(timedelta(hours=100)), (span(10, 348),))
        self.assertEqual(source.requests, [window])

    def test_carry_in_and_transparent_events(self):
        carry = Event(occurrence_id="carry", when=span(7, 10))
        note = Event(occurrence_id="note", when=span(10, 11), busy=False)
        source = Source(note, carry, Event(occurrence_id="old", when=span(7, 9)),
                        Event(occurrence_id="later", when=span(12, 13)))
        schedule = CalendarManager(source).schedule(span(9, 12))
        self.assertEqual(schedule.events, (carry, note))
        self.assertEqual(schedule.busy(), (span(9, 10),))
        self.assertEqual(schedule.free(), (span(10, 12),))

    def test_all_day_across_zones_and_provider_local_ids(self):
        day = TimeRange.days(date(2026, 3, 8), date(2026, 3, 9),
                             ZoneInfo("America/New_York"))
        a = Source(Event(occurrence_id="1", when=day, all_day=True))
        b = Source(Event(occurrence_id="1", when=span(2, 6)))
        schedule = CalendarManager(a, b).schedule(span(0, 30))
        self.assertEqual(len(schedule.events), 2)
        self.assertEqual(schedule.busy(), (span(2, 28),))
        self.assertEqual(schedule.free(), (span(0, 2), span(28, 30)))

    def test_incomplete_page_never_returns_partial_availability(self):
        class Broken(Source):
            def events(self, window):
                yield Event(occurrence_id="id", when=span(9, 11))
                raise OSError("private account")

        with self.assertRaises(CalendarUnavailable) as caught:
            CalendarManager(Source(), Broken()).schedule(span(8, 17))
        self.assertNotIn("private", str(caught.exception))

    def test_malformed_or_conflicting_results(self):
        item = Event(occurrence_id="same", when=span(8, 9))
        changed = Event(occurrence_id="same", when=span(10, 11))
        for source in (Source(None), Source(item, changed)):
            with self.assertRaises(CalendarUnavailable):
                CalendarManager(source).schedule(span(8, 17))

    def test_event_details_stay_out_of_repr_and_availability(self):
        event = Event(occurrence_id="private-id", when=span(8, 10),
                      series_id="private-series", title="private-title")
        schedule = CalendarManager(Source(event)).schedule(span(8, 11))
        self.assertNotIn("private", repr((event, schedule, schedule.busy(), schedule.free())))
        self.assertEqual(schedule.events[0].title, "private-title")

    def test_invalid_events(self):
        for args in ({"occurrence_id": " "}, {"occurrence_id": "x", "busy": None}):
            with self.assertRaises(ValueError):
                Event(when=span(8, 10), **args)
