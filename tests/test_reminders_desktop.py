import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from somi.lifecycle import Lifecycle
from somi.reminders import AlertDue, Reminders


class DesktopReminderTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.now = 1_800_000_000
        self.reminders = Reminders(root / "reminders.sqlite3", clock=lambda: self.now)
        self.control = Lifecycle()
        self.control.set_reminders(self.reminders)

    def request(self, op, **fields):
        return self.control.request({"op": op, **fields})

    def test_desktop_timer_wakes_schedule_with_no_previous_deadline(self):
        self.reminders.refresh()
        self.reminders.check()
        added = self.request("reminder-add", kind="timer", label="", when="10 seconds")
        self.assertTrue(added["changed"])
        with self.assertRaises(AlertDue):
            self.reminders.check()
        messages = []
        self.reminders.pending_audio(lambda text: messages.append(text) or True)
        self.assertEqual(messages, [])
        self.now += 10
        self.reminders.pending_audio(lambda text: messages.append(text) or True)
        self.assertEqual(messages, ["Your timer for 10 seconds is up."])
        self.assertEqual(self.request("reminder-list", offset=0)["rows"], [])

    def test_cancel_matches_occurrence_and_leaves_claimed_alert_alone(self):
        self.reminders.schedule.add("reminder", "Synthetic", self.now + 1, repeat=1)
        item = self.request("reminder-list", offset=0)["rows"][0]
        self.assertFalse(self.request("reminder-cancel", id=item["id"], due=item["due"] - 1)["changed"])
        self.now += 1
        self.assertIsNotNone(self.reminders.schedule.claim(self.now))
        self.assertFalse(self.request("reminder-cancel", id=item["id"], due=item["due"])["changed"])
        self.now += 120
        self.assertTrue(self.request("reminder-cancel", id=item["id"], due=item["due"])["changed"])

    def test_unicode_labels_fit_the_pipe_and_state_contains_no_schedule(self):
        for seconds in range(4):
            self.reminders.schedule.add("timer", "𝓐" * 160, self.now + seconds)
        first = self.request("reminder-list", offset=0)
        self.assertTrue(first["hasMore"])
        self.assertLessEqual(len(json.dumps(first)), 8192)
        self.assertEqual(len(self.request("reminder-list", offset=1)["rows"]), 1)
        self.assertNotIn("rows", self.request("status")["state"])
