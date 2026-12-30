from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from somi.reminders.store import Schedule


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "alerts.sqlite3"
        self.db = Schedule(self.path)

    def test_empty_schedule_creates_no_file(self):
        self.assertIsNone(self.db.next_due())
        self.assertFalse(self.db.upcoming())
        self.assertFalse(self.path.exists())

    def test_restart_overdue_and_simultaneous_timers(self):
        self.db.add("timer", "tea", 30)
        self.db.add("timer", "oven", 30)
        self.assertFalse(self.db.add("timer", "oven", 30))
        self.assertIsNone(self.db.claim(29))
        restart = Schedule(self.path)
        for label in ("tea", "oven"):
            alert = restart.claim(60)
            self.assertEqual(alert.label, label)
            restart.delivered(alert, 60)
        self.assertFalse(self.db.upcoming())

    def test_failed_playback_retries_without_double_delivery(self):
        self.db.add("reminder", "it's time", 10)
        alert = self.db.claim(10)
        self.assertIsNone(Schedule(self.path).claim(11))
        self.assertEqual(self.db.next_due(), 130)
        self.assertEqual(self.db.claim(130), alert)
        self.db.delivered(alert, 131)
        self.assertIsNone(self.db.next_due())

    def test_recurring_catches_up_once_and_preserves_wall_clock(self):
        for days, expected in [(1, 18), (7, 22)]:
            self.db.add("reminder", "check", datetime(2026, 1, 1, 8).timestamp(), days)
            now = datetime(2026, 1, 17, 9).timestamp()
            alert = self.db.claim(now)
            self.db.delivered(alert, now)
            self.assertEqual(datetime.fromtimestamp(self.db.next_due()), datetime(2026, 1, expected, 8))
            self.assertFalse(self.db.cancel(alert))
            self.assertTrue(self.db.cancel(self.db.upcoming()[0]))
