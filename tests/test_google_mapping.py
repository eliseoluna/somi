import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from somi.calendar.google_mapping import parse_event


class ParseEventTests(unittest.TestCase):

    def setUp(self):
        self.zone = ZoneInfo("America/New_York")

    def assertUtc(self, value, expected):
        self.assertEqual((value, value.tzinfo), (expected, timezone.utc))

    def test_expanded_recurrence_and_offset(self):
        item = {
            "id": "standup_20240701T130000Z",
            "recurringEventId": "standup",
            "summary": "Standup",
            "start": {"dateTime": "2024-07-01T09:00:00-04:00"},
            "end": {"dateTime": "2024-07-01T09:30:00-04:00"},
        }
        event = parse_event(item, self.zone)
        self.assertEqual(event.occurrence_id, "standup_20240701T130000Z")
        self.assertEqual(event.series_id, "standup")
        self.assertEqual(event.title, "Standup")
        self.assertTrue(event.busy)
        self.assertFalse(event.all_day)
        self.assertUtc(event.when.start, datetime(2024, 7, 1, 13, tzinfo=timezone.utc))
        self.assertUtc(event.when.end, datetime(2024, 7, 1, 13, 30, tzinfo=timezone.utc))

    def test_single_transparent_event_positive_offset(self):
        item = {
            "id": "one-off",
            "summary": "Lunch",
            "start": {"dateTime": "2024-01-15T12:30:00+02:00"},
            "end": {"dateTime": "2024-01-15T13:15:00+02:00"},
            "transparency": "transparent",
        }
        event = parse_event(item, self.zone)
        self.assertIsNone(event.series_id)
        self.assertFalse(event.busy)
        self.assertFalse(event.all_day)
        self.assertUtc(event.when.start, datetime(2024, 1, 15, 10, 30, tzinfo=timezone.utc))
        self.assertUtc(event.when.end, datetime(2024, 1, 15, 11, 15, tzinfo=timezone.utc))

    def test_all_day_dst_spring_forward(self):
        item = {
            "id": "holiday",
            "summary": "Holiday",
            "start": {"date": "2024-03-10"},
            "end": {"date": "2024-03-11"},
        }
        event = parse_event(item, self.zone)
        self.assertTrue(event.all_day)
        self.assertTrue(event.busy)
        self.assertEqual(event.title, "Holiday")
        self.assertUtc(event.when.start, datetime(2024, 3, 10, 5, tzinfo=timezone.utc))
        self.assertUtc(event.when.end, datetime(2024, 3, 11, 4, tzinfo=timezone.utc))

    def test_cancelled_tombstone_is_none(self):
        item = {"id": "standup_20240310", "status": "cancelled", "recurringEventId": "standup"}
        self.assertIsNone(parse_event(item, self.zone))

    def test_naive_and_malformed_times_raise(self):
        for field, bad in (("start", "2024-01-15T09:00:00"), ("end", "not-a-time")):
            item = {"id": "bad", "start": {"dateTime": "2024-01-15T09:00:00Z"},
                    "end": {"dateTime": "2024-01-15T10:00:00Z"}}
            item[field] = {"dateTime": bad}
            with self.assertRaises(ValueError):
                parse_event(item, self.zone)
