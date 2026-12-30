import json
import unittest
from unittest.mock import Mock, patch

import httpx
from openai import OpenAI

from somi import llm
from somi.tools import registry
from somi.tools.weather import Weather, Place


def event(delta, reason=None):
    data = {"choices": [{"index": 0, "delta": delta, "finish_reason": reason}]}
    return "data: " + json.dumps(data) + "\n\n"


def fragment(index, arguments, name=None):
    call = {"index": index, "function": {"arguments": arguments}}
    if name:
        call.update(id=f"id{index}", type="function")
        call["function"]["name"] = name
    return event({"tool_calls": [call]})


class ToolTests(unittest.TestCase):
    def setUp(self):
        llm.clear_history()
        self.addCleanup(llm.clear_history)
        self.handler = Mock(return_value="42")
        tool = registry.Tool("count", "Count", {"value": "number"}, self.handler)
        self.enterContext(patch.dict(registry.TOOLS, {"count": tool}, clear=True))
        self.enterContext(patch.object(llm.settings, "get", side_effect=lambda s, k: {
            "mode": "auto", "base_url": "https://api.deepseek.com", "model": "test",
        }[k]))
        self.requests = []
        self.responses = []

        def respond(request):
            self.requests.append(json.loads(request.content))
            data = self.responses.pop(0)
            if isinstance(data, dict):
                return httpx.Response(200, json=data)
            return httpx.Response(200, headers={"content-type": "text/event-stream"},
                                  text=data + "data: [DONE]\n\n")

        self.client = self.enterContext(OpenAI(api_key="synthetic", max_retries=0,
            http_client=httpx.Client(transport=httpx.MockTransport(respond))))
        self.call = fragment(0, '{"value":"6"}', "count") + event({}, "tool_calls")

    def test_interleaved_calls_then_stream_only_answer(self):
        self.responses = [
            fragment(0, '{"val', "count") + fragment(1, '{}', "unknown")
            + fragment(0, 'ue":"6"}') + event({}, "tool_calls"),
            event({"content": "Forty"}) + event({"content": " two."}, "stop"),
        ]
        with llm.stream_chat("ask", self.client) as stream:
            self.assertEqual(list(stream), ["Forty", " two."])
            self.assertFalse(llm._history)
        self.handler.assert_called_once_with(value="6")
        self.assertEqual(self.requests[0]["tools"][0]["function"]["name"], "count")
        self.assertNotIn("tools", self.requests[1])
        first, second = self.requests[1]["messages"][-2:]
        self.assertEqual(first["tool_call_id"], "id0")
        self.assertEqual(json.loads(first["content"]), {"result": "42"})
        self.assertIn("error", json.loads(second["content"]))
        self.assertEqual([m["content"] for m in llm._history], ["ask", "Forty two."])

    def test_repeated_or_truncated_calls_do_not_commit(self):
        for responses in ([self.call, self.call], [fragment(0, "{}", "count")],
                          [fragment(4, "{}", "count")], [self.call, event({}, "stop")]):
            self.responses = responses
            with self.assertRaises(llm.ChatError), llm.stream_chat("ask", self.client) as stream:
                list(stream)
            self.assertFalse(llm._history)
        self.assertEqual(self.handler.call_count, 2)

    def test_disabled_provider_tools_block_unsolicited_calls(self):
        self.responses = [self.call]
        with patch.object(llm.settings, "get", return_value="off"):
            with self.assertRaises(llm.ChatError), llm.stream_chat("ask", self.client) as stream:
                list(stream)
        self.assertNotIn("tools", self.requests[0])
        self.handler.assert_not_called()
        self.assertFalse(llm._history)

    def test_streamed_weather_result_excludes_configured_city(self):
        weather = Weather(Mock(), Place("Private City"), False)
        self.responses = [
            fragment(0, '{"day":"tomorrow","detail":"hourly"}', "weather") + event({}, "tool_calls"),
            event({"content": "Bring an umbrella."}, "stop"),
        ]
        with (
            patch.object(llm, "_weather", weather),
            patch.object(weather, "lookup", return_value=[{"precipitation_percent": 80}]) as lookup,
            llm.stream_chat("Should I bring an umbrella tomorrow?", self.client) as stream,
        ):
            self.assertEqual(list(stream), ["Bring an umbrella."])
        lookup.assert_called_once_with(weather.home, "tomorrow", "hourly")
        self.assertNotIn("Private City", str(self.requests))
        self.assertIn("precipitation_percent", self.requests[-1]["messages"][-1]["content"])
        self.assertNotIn("precipitation_percent", str(llm._history))
        self.assertEqual(llm._history[-1]["content"], "Bring an umbrella.")

    def test_tool_answer_interrupted_during_playback(self):
        self.responses = [self.call, event({"content": "Forty two."}, "stop")]
        with self.assertRaises(RuntimeError), llm.stream_chat("ask", self.client) as stream:
            list(stream)
            raise RuntimeError("playback interrupted")
        self.assertFalse(llm._history)

    def test_invalid_or_disallowed_calls_never_run(self):
        for raw in ('{}', '[]', '{', '{"value":3}', '{"value":"a","extra":"b"}',
                    '{"value":"a","value":"b"}', json.dumps({"value": "a"*121})):
            self.assertIn("error", json.loads(registry.result("count", raw)))
        for flags in ({"network": True}, {"permission": "confirm"}):
            registry.TOOLS["blocked"] = registry.Tool("blocked", "", {}, self.handler, **flags)
            self.assertEqual(len(registry.schemas()), 1)
            self.assertIn("error", json.loads(registry.result("blocked", "{}")))
        self.handler.assert_not_called()

    def test_cancelled_stream_never_starts_another_request(self):
        self.responses = [event({"content": "Checking."}) + self.call]
        with self.assertRaises(RuntimeError), llm.stream_chat("ask", self.client) as stream:
            next(stream)
            raise RuntimeError("cancelled")
        self.assertEqual(list(stream), [])
        self.handler.assert_not_called()
        self.assertFalse(llm._history)

    def test_non_streaming_tool(self):
        call = {"type": "function", "id": "call", "function": {
            "name": "count", "arguments": '{"value":"1"}'}}
        self.responses = [
            {"choices": [{"finish_reason": "tool_calls", "message": {
                "role": "assistant", "content": None, "tool_calls": [call]}}]},
            {"choices": [{"finish_reason": "stop", "message": {
                "role": "assistant", "content": "Done."}}]},
        ]
        self.assertEqual(llm.chat("ask", self.client), "Done.")
        self.handler.assert_called_once_with(value="1")
