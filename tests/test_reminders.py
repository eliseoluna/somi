from datetime import datetime
from pathlib import Path
import tempfile
import unittest

from somi.reminders.commands import Commands
from somi.reminders.store import Schedule


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.store = Schedule(Path(self.enterContext(tempfile.TemporaryDirectory())) / "test.db")
        self.commands = Commands(self.store)
        self.now = datetime(2026, 1, 5, 12).timestamp()

    def ask(self, text, after=0):
        return self.commands.handle(text, self.now + after)

    def test_multiple_timers_and_specific_cancel(self):
        self.assertIn("25 minutes", self.ask("Set a twenty five minute timer."))
        self.ask("Start a 10-second timer.")
        self.assertIn("5 seconds left", self.ask("List my timers", 5))
        self.assertIn("Which one", self.ask("Cancel my timer"))
        self.assertIn("yes or no", self.ask("Cancel timer two"))
        self.ask("no")
        self.assertIn("yes or no", self.ask("Cancel timer number 2"))
        self.assertEqual(len(self.store.upcoming()), 2)
        self.assertIn("Cancelled", self.ask("yes", 8))
        self.assertEqual(self.store.upcoming()[0].id, 1)

    def test_expiry_rejection_and_unrelated_turn(self):
        self.ask("Set a timer for five minutes")
        for answer in ("no", "unrelated"):
            self.ask("Cancel timer")
            self.ask(answer)
            self.assertIsNone(self.ask("yes"))
        self.ask("Cancel timer")
        self.assertIn("Nothing", self.ask("yes", 31))
        self.assertEqual(len(self.store.upcoming()), 1)

    def test_reminder_times_and_recurrence(self):
        for question in ("Remind me in 30 minutes to check the laundry.",
                         "Remind me to stretch every day at nine AM.",
                         "Remind me every Friday at 6 PM to call Jo.",
                         "Remind me to call Sam tomorrow at 5 p.m."):
            self.assertIn("I'll remind you", self.ask(question))
        items = self.store.upcoming()
        self.assertEqual([item.repeat for item in items], [0, 1, 0, 7])
        self.assertEqual(items[0].due, self.now + 1800)
        self.assertIn("check the laundry", self.ask("What are my reminders?"))
        self.assertEqual(items[2].label, "call Sam")
        self.assertIn("already set", self.ask("Remind me to call Sam tomorrow at 5 pm"))

    def test_invalid_requests_fail_locally(self):
        for phrase in ("Remind me to read", "Remind me at 5 to read", "Set a timer for zero hours",
                       "Remind me to read today at 8 AM", "Remind me in 5 minutes to !!!"):
            self.assertIn("Please", self.ask(phrase))
        self.assertIsNone(self.ask("Explain how a timer works"))
        self.assertFalse(self.store.upcoming())

    def test_polite_commands_are_local(self):
        self.ask("Can you please remind me to walk in twenty minutes?")
        self.ask("Set a reminder for tomorrow at 10 AM to make coffee.")
        self.assertEqual([a.label for a in self.store.upcoming()], ["walk", "make coffee"])

    def test_conversational_timer_and_reminder_requests(self):
        self.assertIn("Timer set", self.ask("Timer for three minutes please"))
        self.assertIn("Timer set", self.ask("Please start me a five-minute timer"))
        self.assertIn("2 minutes left", self.ask("How much longer on my timer?", 60))
        self.assertIn("5 minutes left", self.ask("Which timers are running?"))
        self.ask("Could you add a reminder to call Jo in ten minutes?")
        self.assertIn("call Jo", self.ask("What reminders do I have?"))
        self.assertIsNone(self.ask("How do I use a timer?"))
        self.assertEqual(len(self.store.upcoming()), 3)

    def test_follow_ups_only_list_the_last_kind(self):
        self.assertIsNone(self.ask("How much longer?"))
        self.ask("Set a timer for six minutes")
        self.assertIn("5 minutes left", self.ask("How much longer?", 60))
        self.ask("Add a reminder to walk in ten minutes")
        self.assertIn("walk", self.ask("Read them back"))
        self.assertIn("Timer", self.ask("What about my timers?"))
        self.ask("Unrelated topic")
        self.assertIsNone(self.ask("List them"))
        self.assertEqual(len(self.store.upcoming()), 2)
