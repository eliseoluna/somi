"""Exercise the real SDK and conversation loop without a network or microphone."""

import io
import json
import unittest
from contextlib import redirect_stderr
from unittest.mock import Mock, patch

import httpx
import numpy as np
from openai import OpenAI

from somi import llm, main


class SessionTests(unittest.TestCase):
    def test_rate_limit_then_success_then_stop(self):
        requests = []

        def respond(request):
            requests.append(json.loads(request.content))
            if len(requests) == 1:
                return httpx.Response(429, json={"error": {"message": "private"}})
            return httpx.Response(200, json={"choices": [
                {"index": 0, "message": {"role": "assistant", "content": "**Ready**"}}
            ]})

        llm.clear_history()
        self.addCleanup(llm.clear_history)
        client = self.enterContext(OpenAI(
            api_key="test-key", base_url="https://example.invalid", max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(respond)),
        ))
        self.enterContext(patch.object(llm, "get_llm_client", return_value=client))
        self.enterContext(patch.object(llm.settings, "get", return_value="test-model"))
        self.enterContext(patch.object(main, "logger", main.logging.Logger("session-test")))
        self.enterContext(patch.object(main, "listen_for_wake_word",
                                       side_effect=[None, None, KeyboardInterrupt]))
        self.enterContext(patch.object(main, "record_until_silence", return_value=np.ones(512)))
        self.enterContext(patch.object(main, "transcribe", side_effect=["first", "second"]))
        tts = Mock()
        tts.synthesize.return_value = (b"wav", 24000)
        self.enterContext(patch.object(main, "get_tts_backend", return_value=tts))
        play = self.enterContext(patch.object(main, "play"))
        with redirect_stderr(io.StringIO()) as console:
            main.main()
        self.assertEqual(len(requests), 2)
        self.assertEqual(requests[1]["messages"][1:], [{"role": "user", "content": "second"}])
        tts.synthesize.assert_called_once_with("Ready")
        play.assert_called_once_with(b"wav", 24000)
        events = [json.loads(line) for line in console.getvalue().splitlines()]
        self.assertEqual(events[2]["status"], 429)
        self.assertEqual(events[-1]["event"], "stopped")
        for secret in ("test-key", "private", "second", "Ready"):
            self.assertNotIn(secret, console.getvalue())
