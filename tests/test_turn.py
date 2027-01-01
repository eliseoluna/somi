from contextlib import nullcontext
import json
import unittest
from threading import Event
from unittest.mock import Mock, call, patch

import httpx
import numpy as np
from openai import APITimeoutError, AuthenticationError

from somi import main
from somi.tts import remote


class TurnTests(unittest.TestCase):
    def setUp(self):
        for name in ("record_until_silence", "transcribe", "stream_chat", "play"):
            setattr(self, name, self.enterContext(patch.object(main, name)))
        self.monitor = self.enterContext(patch.object(main, "monitor_response", return_value=nullcontext(None)))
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

    def test_stream_and_synthesis_overlap_ordered_playback(self):
        playing = Event()
        ready = Event()

        def chunks():
            yield "**Welcome!** The"
            self.assertTrue(playing.wait(2))
            yield " price is 3.50. Anything else?"

        def synthesize(sentence):
            if sentence == "The price is 3 point five zero.":
                ready.set()
            return sentence.encode(), 24000

        def play(wav, rate):
            playing.set()
            self.assertTrue(ready.wait(2))

        self.stream_chat.return_value = nullcontext(chunks())
        self.tts.synthesize.side_effect = synthesize
        self.play.side_effect = play
        self.assertTrue(main.run_turn(self.tts))
        self.stream_chat.assert_called_once_with("hello")
        self.assertEqual(self.play.call_args_list, [
            call(b"Welcome!", 24000), call(b"The price is 3 point five zero.", 24000),
            call(b"Anything else?", 24000),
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
            yield from 'hy?!" Wait... More'
        self.stream_chat.return_value = nullcontext(chunks())
        main.run_turn(self.tts)
        self.assertEqual(self.tts.synthesize.call_args_list, [
            call("Dr. J. Smith paid 3 point five zero."), call('"Why?!"'), call("Wait..."), call("More")
        ])

    def test_interrupt_replaces_remaining_sentences(self):
        replacement = np.zeros(512)
        self.stream_chat.side_effect = [nullcontext(["One. Two."]), nullcontext(["Three."])]
        self.play.side_effect = [main.Interrupted(replacement), None]
        with self.assertLogs(main.logger, "INFO") as logs:
            self.assertTrue(main.run_turn(self.tts))
        event = json.loads(main.EventFormatter().format(logs.records[-1]))
        self.assertEqual(event["event"], "turn_complete")
        self.assertNotIn("capture_ms", event)
        self.record_until_silence.assert_called_once()
        self.assertIs(self.transcribe.call_args.args[0], replacement)
        self.assertEqual(self.play.call_count, 2)
        self.tts.synthesize.assert_called_with("Three.")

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

    def test_interrupt_while_waiting_for_first_chunk(self):
        started, release, closed = Event(), Event(), Event()
        replacement = np.ones(16)

        def chunks():
            try:
                started.set()
                release.wait(3)
                yield "Stale."
            finally:
                closed.set()

        def listen():
            self.assertTrue(started.wait(2))
            raise main.Interrupted(replacement)

        self.monitor.side_effect = [nullcontext(listen), nullcontext(None)]
        self.stream_chat.side_effect = [nullcontext(chunks()), nullcontext(["Replacement."])]
        try:
            self.assertTrue(main.run_turn(self.tts))
        finally:
            release.set()
        self.assertTrue(closed.wait(2))
        self.tts.synthesize.assert_called_once_with("Replacement.")
        self.assertIs(self.transcribe.call_args.args[0], replacement)

    def test_interrupt_during_synthesis_discards_result(self):
        started, release, finished = Event(), Event(), Event()

        def synthesize(text):
            started.set()
            release.wait(3)
            finished.set()
            return b"stale", 24000

        def listen():
            self.assertTrue(started.wait(2))
            raise main.Interrupted(np.ones(16))

        self.monitor.return_value = nullcontext(listen)
        self.stream_chat.return_value = nullcontext(["One. Two. Three."])
        self.transcribe.side_effect = ["first", ""]
        self.tts.synthesize.side_effect = synthesize
        try:
            self.assertFalse(main.run_turn(self.tts))
        finally:
            release.set()
        self.assertTrue(finished.wait(2))
        self.play.assert_not_called()
        self.tts.synthesize.assert_called_once_with("One.")

    def test_remote_replacement_does_not_wait_for_stale_request(self):
        started, release, finished = Event(), Event(), Event()

        def synthesize(text):
            if text == "Old.":
                started.set()
                release.wait(3)
                finished.set()
                return b"stale", 24000
            self.assertFalse(finished.is_set())
            return b"fresh", 24000

        def listen():
            self.assertTrue(started.wait(2))
            raise main.Interrupted(np.ones(16))

        self.monitor.side_effect = [nullcontext(listen), nullcontext(None)]
        self.stream_chat.side_effect = [nullcontext(["Old."]), nullcontext(["New."])]
        with patch.object(remote, "synthesize", side_effect=synthesize):
            try:
                self.assertTrue(main.run_turn(remote))
            finally:
                release.set()
            self.assertTrue(finished.wait(2))
        self.play.assert_called_once_with(b"fresh", 24000)

    def test_partial_stream_failure_does_not_speak_tail(self):
        def chunks():
            yield "First. Partial"
            raise httpx.ReadTimeout("private")

        self.stream_chat.return_value = nullcontext(chunks())
        with self.assertLogs(main.logger, "WARNING") as logs:
            self.assertFalse(main.run_turn(self.tts))
        self.assertEqual(logs.records[0].stage, "chat")
        self.tts.synthesize.assert_called_once_with("First.")

    def test_local_commands_end_conversation_without_chat(self):
        for phrase in ("stop", "  STOP.  ", "never mind", "Never   Mind!", "Nevermind.",
                       "go to sleep", "go  to   sleep?"):
            with self.subTest(phrase=phrase):
                self.transcribe.return_value = phrase
                self.assertFalse(main.run_turn(self.tts))
        self.stream_chat.assert_not_called()
        self.tts.synthesize.assert_not_called()

    def test_embedded_commands_still_reach_chat(self):
        for text in ("stop now", "please stop", "I want to go to sleep", "go to sleeps",
                     "stop, please", "How do I stop a timer?"):
            with self.subTest(text=text):
                self.transcribe.return_value = text
                self.stream_chat.return_value = nullcontext(["Okay."])
                self.assertTrue(main.run_turn(self.tts))
                self.stream_chat.assert_called_with(text)

    def test_interrupted_stop_skips_follow_up(self):
        self.transcribe.side_effect = ["tell me more", "Stop!"]
        self.stream_chat.return_value = nullcontext(["One. Two."])
        self.play.side_effect = main.Interrupted(np.ones(512))
        main.conversation(self.tts, 5)
        self.stream_chat.assert_called_once_with("tell me more")
        self.record_until_silence.assert_called_once()
        self.play.assert_called_once()

    def test_turn_timings_exclude_text(self):
        self.stream_chat.return_value = nullcontext(["sensitive reply. Second."])
        with self.assertLogs(main.logger, "INFO") as logs:
            self.assertTrue(main.run_turn(self.tts))
        event = json.loads(main.EventFormatter().format(logs.records[-1]))
        for name in ("capture_ms", "transcription_ms", "first_token_ms", "first_synthesis_ms",
                     "first_audio_ms", "playback_dispatch_ms", "elapsed_ms"):
            self.assertGreaterEqual(event[name], 0)
        self.assertGreaterEqual(event["elapsed_ms"], event["capture_ms"])
        self.assertGreaterEqual(event["elapsed_ms"], event["playback_dispatch_ms"])
        self.assertGreaterEqual(event["playback_dispatch_ms"], event["first_audio_ms"])
        self.assertGreaterEqual(event["first_audio_ms"], event["transcription_ms"])
        self.assertNotIn("sensitive", str(event))
        self.assertNotIn("hello", str(event))

    def test_model_failures_are_private_and_next_turn_succeeds(self):
        self.transcribe.side_effect = [RuntimeError("private"), "hello", "again"]
        self.stream_chat.side_effect = [nullcontext(["First."]), nullcontext(["Second."])]
        self.tts.synthesize.side_effect = [ValueError("private"), (b"ok", 24000)]
        with self.assertLogs(main.logger, "WARNING") as logs:
            self.assertFalse(main.run_turn(self.tts))
            self.assertFalse(main.run_turn(self.tts))
            self.assertTrue(main.run_turn(self.tts))
        self.assertEqual([r.stage for r in logs.records], ["transcription", "synthesis"])
        self.assertNotIn("private", str(logs.output))
        self.play.assert_called_once_with(b"ok", 24000)

    def test_invalid_remote_audio_returns_to_wake(self):
        from somi.play import play
        self.stream_chat.return_value = nullcontext(["Response."])
        self.play.side_effect = play
        with self.assertLogs(main.logger, "WARNING") as logs:
            self.assertFalse(main.run_turn(self.tts))
        self.assertEqual(logs.records[0].stage, "playback")
        self.assertEqual(logs.records[0].error, "LibsndfileError")
