from contextlib import nullcontext
import json
import unittest
from unittest.mock import Mock, call, patch

import httpx
import numpy as np
from openai import APITimeoutError, AuthenticationError

from somi import main


class TurnTests(unittest.TestCase):
    def setUp(self):
        for name in ("record_until_silence", "transcribe", "stream_chat", "play"):
            setattr(self, name, self.enterContext(patch.object(main, name)))
        self.record_until_silence.return_value = np.ones(512)
        self.transcribe.return_value = "hello"
        self.tts = Mock()
        self.tts.synthesize.return_value = (b"wav", 24000)

    def test_api_errors_do_not_end_session(self):
        request = httpx.Request("POST", "https://example.invalid")
        self.stream_chat.side_effect = [
            APITimeoutError(request),
            AuthenticationError("private", response=httpx.Response(401, request=request), body=None),
            nullcontext(["recovered"]),
        ]
        with self.assertLogs(main.logger, "WARNING") as captured:
            for _ in range(3):
                main.run_turn(self.tts)
        self.assertNotIn("private", str(captured.output))
        self.tts.synthesize.assert_called_once_with("recovered")
        self.play.assert_called_once_with(b"wav", 24000)

    def test_no_audio_skips_transcription(self):
        self.record_until_silence.return_value = np.array([])
        main.run_turn(self.tts)
        self.transcribe.assert_not_called()
        self.stream_chat.assert_not_called()

    def test_blank_transcript_stays_local(self):
        for text in ("", "   "):
            self.transcribe.return_value = text
            main.run_turn(self.tts)
        self.stream_chat.assert_not_called()
        self.tts.synthesize.assert_not_called()

    def test_log_fields_exclude_content_and_exception_details(self):
        self.stream_chat.side_effect = httpx.ReadTimeout("sensitive details")
        with self.assertLogs(main.logger, "WARNING") as logs:
            main.run_turn(self.tts)
        event = json.loads(main.EventFormatter().format(logs.records[0]))
        self.assertEqual(event["stage"], "chat")
        self.assertEqual(event["error"], "ReadTimeout")
        self.assertNotIn("sensitive", str(event))
        self.assertNotIn("hello", str(event))

    def test_plays_each_sentence_before_synthesizing_the_next(self):
        self.stream_chat.return_value = nullcontext(["**Welcome!** The price is 3.50. Anything else?"])
        events = Mock()
        events.attach_mock(self.tts.synthesize, "speak")
        events.attach_mock(self.play, "play")
        self.tts.synthesize.side_effect = [(b"a", 24000), (b"b", 22050), (b"c", 24000)]
        main.run_turn(self.tts)
        self.stream_chat.assert_called_once_with("hello")
        self.assertEqual(events.mock_calls, [
            call.speak("Welcome!"), call.play(b"a", 24000),
            call.speak("The price is 3.50."), call.play(b"b", 22050),
            call.speak("Anything else?"), call.play(b"c", 24000),
        ])

    def test_no_words_skips_synthesis(self):
        self.stream_chat.return_value = nullcontext([" ... !!! "])
        main.run_turn(self.tts)
        self.tts.synthesize.assert_not_called()

    def test_remote_synthesis_failure_stops_remaining_sentences(self):
        self.stream_chat.return_value = nullcontext(["One. Two. Three."])
        self.tts.synthesize.side_effect = [(b"a", 24000), httpx.ReadTimeout("timeout")]
        with self.assertLogs(main.logger, "WARNING") as logs:
            main.run_turn(self.tts)
        self.assertEqual(logs.records[0].stage, "synthesis")
        self.play.assert_called_once_with(b"a", 24000)
        self.assertEqual(self.tts.synthesize.call_count, 2)

    def test_streamed_boundaries_and_early_playback(self):
        def chunks():
            yield 'Dr. J. Smith paid 3.50. "W'
            self.play.assert_called_once_with(b"wav", 24000)
            yield from 'hy?!" Wait... More'
        self.stream_chat.return_value = nullcontext(chunks())
        main.run_turn(self.tts)
        self.assertEqual(self.tts.synthesize.call_args_list, [
            call("Dr. J. Smith paid 3.50."), call('"Why?!"'), call("Wait..."), call("More")
        ])

    def test_interrupt_replaces_remaining_sentences(self):
        replacement = np.zeros(512)
        self.stream_chat.side_effect = [nullcontext(["One. Two."]), nullcontext(["Three."])]
        self.play.side_effect = [main.Interrupted(replacement), None]
        main.run_turn(self.tts)
        self.record_until_silence.assert_called_once()
        self.assertIs(self.transcribe.call_args.args[0], replacement)
        self.assertEqual(self.tts.synthesize.call_args_list, [call("One."), call("Three.")])

    def test_follow_ups_until_silence(self):
        self.record_until_silence.side_effect = [np.ones(1), np.ones(1), np.array([])]
        self.stream_chat.side_effect = [nullcontext(["Yes."]), nullcontext(["Okay."])]
        main.conversation(self.tts, 3)
        self.assertEqual(self.record_until_silence.call_args_list, [
            call(start_timeout_sec=4), call(start_timeout_sec=3), call(start_timeout_sec=3)
        ])
        self.assertEqual(self.transcribe.call_count, 2)
        self.assertEqual(self.play.call_count, 2)

    def test_disabled_follow_up_returns_after_reply(self):
        self.stream_chat.return_value = nullcontext(["Okay."])
        main.conversation(self.tts, 0)
        self.record_until_silence.assert_called_once()
