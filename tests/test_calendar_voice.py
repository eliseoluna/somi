from contextlib import nullcontext
import unittest
from unittest.mock import Mock, patch

import numpy as np

from somi import dev, main
from somi.calendar import voice
from somi.tts import remote


class VoiceTests(unittest.TestCase):
    def setUp(self):
        for name in ("transcribe", "play", "stream_chat"):
            setattr(self, name, self.enterContext(patch.object(main, name)))
        self.enterContext(patch.object(main, "record_until_silence", return_value=np.ones(1)))
        self.enterContext(patch.object(main, "monitor_response", return_value=nullcontext(None)))
        self.enterContext(patch.object(voice, "sys", platform="win32"))
        self.mode = self.enterContext(patch.object(voice.settings, "get", return_value="local"))
        self.answer = self.enterContext(patch.object(voice, "answer", return_value="Secret appointment."))
        self.tts = Mock()
        self.tts.synthesize.return_value = (b"voice", 24000)
        self.stream_chat.side_effect = lambda text: nullcontext(["General answer."])

    def test_private_follow_up_bypasses_model_history_and_dev_transcripts(self):
        self.transcribe.side_effect = ["Am I free tomorrow afternoon?", "What about Friday?", "stop"]
        with dev.session(True), patch("builtins.print") as output:
            main.conversation(self.tts, 4)
        self.assertEqual(self.answer.call_count, 2)
        query = self.answer.call_args.args[0]
        self.assertEqual((query.kind, query.day, query.period), ("free", "friday", "afternoon"))
        self.assertIn("local calendar", str(output.call_args_list))
        for private in ("Secret", "tomorrow", "Friday"):
            self.assertNotIn(private, str(output.call_args_list))
        self.assertEqual(self.play.call_count, 2)
        self.stream_chat.assert_not_called()

    def test_calendar_month_and_week_follow_ups_stay_local(self):
        self.transcribe.side_effect = [
            "What's on my calendar next month?",
            "Can you check for next month?",
            "Can you check about next week?",
            "stop",
        ]
        main.conversation(self.tts, 4)
        self.assertEqual([(call.args[0].kind, call.args[0].day) for call in self.answer.call_args_list],
                         [("schedule", "next month"), ("schedule", "next month"), ("schedule", "next week")])
        self.stream_chat.assert_not_called()

    def test_new_wake_and_topic_switch_clear_context(self):
        self.transcribe.side_effect = ["What's on my calendar?", "Hello", "What about Friday?",
                                       "When's my next meeting?", "stop", "What about Sunday?"]
        main.conversation(self.tts, 4)
        main.conversation(self.tts, 0)
        self.assertEqual(self.answer.call_count, 2)
        self.assertEqual([call.args[0] for call in self.stream_chat.call_args_list],
                         ["Hello", "What about Friday?", "What about Sunday?"])

    def test_interruption_does_not_commit_follow_up(self):
        self.transcribe.side_effect = ["What's on my calendar?", "What about Friday?"]
        self.play.side_effect = [main.Interrupted(np.ones(1)), None]
        main.run_turn(self.tts)
        self.stream_chat.assert_called_once_with("What about Friday?")

    def test_remote_speech_and_tools_off_do_not_query_calendar(self):
        self.transcribe.return_value = "What's on my calendar today?"
        with patch.object(remote, "synthesize", return_value=(b"voice", 24000)) as speech:
            main.run_turn(remote)
            self.assertIn("local speech", speech.call_args.args[0])
        self.mode.return_value = "off"
        main.run_turn(self.tts)
        self.assertIn("disabled", self.tts.synthesize.call_args.args[0])
        self.answer.assert_not_called()
        self.stream_chat.assert_not_called()

    def test_write_request_stays_local(self):
        self.transcribe.return_value = "Cancel my appointment with Alex"
        main.run_turn(self.tts)
        self.answer.assert_not_called()
        self.stream_chat.assert_not_called()
        self.assertNotIn("Alex", str(self.tts.synthesize.call_args_list))
