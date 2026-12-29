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
            self.assertTrue(requests[-1]["stream"])
            event = {"choices": [{"index": 0, "delta": {"content": "**Ready**"},
                                  "finish_reason": "stop"}]}
            return httpx.Response(200, headers={"content-type": "text/event-stream"},
                                  text=f"data: {json.dumps(event)}\n\ndata: [DONE]\n\n")
        llm.clear_history()
        self.addCleanup(llm.clear_history)

        def make_client():
            return OpenAI(
                api_key="test-key", base_url="https://example.invalid", max_retries=0,
                http_client=httpx.Client(transport=httpx.MockTransport(respond)),
            )

        self.enterContext(patch.object(llm, "get_llm_client", side_effect=make_client))
        self.enterContext(patch.object(
            llm.settings, "get", side_effect=lambda section, key: "5" if section == "audio" else "test-model"
        ))
        self.enterContext(patch.object(main, "logger", main.logging.Logger("session-test")))
        self.enterContext(patch.object(main, "listen_for_wake_word",
                                       side_effect=[None, None, KeyboardInterrupt]))
        self.enterContext(patch.object(
            main, "record_until_silence", side_effect=[np.ones(512)] * 3 + [np.array([])]
        ))
        self.enterContext(patch.object(main, "transcribe", side_effect=["first", "second", "third"]))
        tts = Mock()
        tts.synthesize.return_value = (b"wav", 24000)
        self.enterContext(patch.object(main, "get_tts_backend", return_value=tts))
        play = self.enterContext(patch.object(main, "play"))
        with redirect_stderr(io.StringIO()) as console:
            main.main()
        self.assertEqual(len(requests), 3)
        self.assertEqual(requests[1]["messages"][1:], [{"role": "user", "content": "second"}])
        self.assertEqual(requests[2]["messages"][1:], [
            {"role": "user", "content": "second"},
            {"role": "assistant", "content": "**Ready**"},
            {"role": "user", "content": "third"},
        ])
        self.assertEqual(tts.synthesize.call_count, 2)
        tts.synthesize.assert_called_with("Ready")
        self.assertEqual(play.call_count, 2)
        play.assert_called_with(b"wav", 24000)
        events = [json.loads(line) for line in console.getvalue().splitlines()]
        self.assertEqual(events[2]["status"], 429)
        self.assertEqual(sum(e["event"] == "listening_for_follow_up" for e in events), 2)
        self.assertEqual(events[-1]["event"], "stopped")
        for secret in ("test-key", "private", "second", "Ready"):
            self.assertNotIn(secret, console.getvalue())
