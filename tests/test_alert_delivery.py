from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

import numpy as np

from somi import main, wake
from somi.reminders import AlertDue, Reminders


class AlertDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / "db"
        self.now = 1000
        self.reminders = Reminders(self.path, lambda: self.now)
        self.tts = Mock()
        self.tts.synthesize.return_value = (b"speech", 24000)
        self.play = self.enterContext(patch.object(main, "play"))
        self.provider = self.enterContext(patch.object(main, "stream_chat", side_effect=AssertionError))
        self.enterContext(patch.object(main, "monitor_response", return_value=nullcontext(None)))
        self.enterContext(patch.object(main, "record_until_silence", return_value=np.ones(512)))

    def ask(self, text):
        with patch.object(main, "transcribe", return_value=text):
            return main.run_turn(self.tts, reminders=self.reminders)

    def test_voice_command_and_due_alert_release_microphone(self):
        self.assertTrue(self.ask("Set a timer for 10 seconds"))
        main._deliver(self.tts, self.reminders)
        self.assertEqual(self.play.call_count, 1)
        self.now += 10
        with patch.object(main, "microphone") as mic, patch.object(wake, "_get_model") as model:
            model.return_value.models = {"wake": None}
            with self.assertRaises(AlertDue):
                main.run_turn(self.tts, first=True, reminders=self.reminders)
            mic.return_value.__exit__.assert_called_once()
        main._deliver(self.tts, self.reminders)
        self.assertEqual(self.play.call_count, 2)
        self.tts.synthesize.assert_called_with("Your timer for 10 seconds is up.")
        self.assertFalse(self.reminders.schedule.upcoming())
        self.provider.assert_not_called()

    def test_missed_reminder_and_failed_playback(self):
        self.assertTrue(self.ask("Remind me in 1 minute to water the plants"))
        self.now += 300
        restart = Reminders(self.path, lambda: self.now)
        self.play.side_effect = RuntimeError("speaker")
        with self.assertLogs(main.logger, "WARNING"):
            main._deliver(self.tts, restart)
        self.assertEqual(len(restart.schedule.upcoming()), 1)
        self.play.side_effect = None
        self.now += 121
        main._deliver(self.tts, restart)
        self.assertFalse(restart.schedule.upcoming())
        self.assertIn("Missed reminder.", [call.args[0] for call in self.tts.synthesize.call_args_list])

    def test_synthesis_failure_leaves_alert_for_retry(self):
        self.reminders.schedule.add("timer", "1 minute", self.now)
        self.tts.synthesize.side_effect = ValueError("internal")
        with self.assertLogs(main.logger, "WARNING"):
            main._deliver(self.tts, self.reminders)
        self.assertTrue(self.reminders.schedule.upcoming())
        self.play.assert_not_called()

    def test_interruption_after_save_does_not_create_another_timer(self):
        self.play.side_effect = [main.Interrupted(np.ones(512)), None]
        with patch.object(main, "transcribe", side_effect=["Start a two minute timer", "List timers"]):
            self.assertTrue(main.run_turn(self.tts, reminders=self.reminders))
        self.assertEqual(len(self.reminders.schedule.upcoming()), 1)

    def test_stop_aborts_cancellation(self):
        self.ask("Set a timer for 3 minutes")
        self.ask("Cancel my timer")
        self.assertFalse(self.ask("Never mind"))
        self.assertIsNone(self.reminders.commands.pending)
        self.assertTrue(self.reminders.schedule.upcoming())
