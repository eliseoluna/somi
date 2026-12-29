import json
import unittest
from unittest.mock import Mock, patch

import httpx
import numpy as np
from openai import APITimeoutError, AuthenticationError

from somi import main


class TurnTests(unittest.TestCase):
    def setUp(self):
        for name in ("record_until_silence", "transcribe", "chat", "play"):
            setattr(self, name, self.enterContext(patch.object(main, name)))
        self.record_until_silence.return_value = np.ones(512)
        self.transcribe.return_value = "hello"
        self.tts = Mock()
        self.tts.synthesize.return_value = (b"wav", 24000)

    def test_api_errors_do_not_end_session(self):
        request = httpx.Request("POST", "https://example.invalid")
        self.chat.side_effect = [
            APITimeoutError(request),
            AuthenticationError("private", response=httpx.Response(401, request=request), body=None),
            "recovered",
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
        self.chat.assert_not_called()

    def test_blank_transcript_stays_local(self):
        for text in ("", "   "):
            self.transcribe.return_value = text
            main.run_turn(self.tts)
        self.chat.assert_not_called()
        self.tts.synthesize.assert_not_called()

    def test_log_fields_exclude_content_and_exception_details(self):
        self.chat.side_effect = httpx.ReadTimeout("sensitive details")
        with self.assertLogs(main.logger, "WARNING") as logs:
            main.run_turn(self.tts)
        event = json.loads(main.EventFormatter().format(logs.records[0]))
        self.assertEqual(event["stage"], "chat")
        self.assertEqual(event["error"], "ReadTimeout")
        self.assertNotIn("sensitive", str(event))
        self.assertNotIn("hello", str(event))
