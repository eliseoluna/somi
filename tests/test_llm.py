import unittest
from unittest.mock import Mock, patch

from somi import llm


class HistoryTests(unittest.TestCase):
    def setUp(self):
        llm.clear_history()
        self.addCleanup(llm.clear_history)
        self.enterContext(patch.object(llm.settings, "get", return_value="test"))
        self.client = Mock()
        self.create = self.client.chat.completions.create
        self.create.return_value.choices = [Mock()]
        self.create.return_value.choices[0].message.content = "ok"

    def test_memory_is_bounded_and_alternates(self):
        for i in range(20):
            llm.chat(str(i), self.client)
        self.assertEqual(len(llm._history), 10)
        self.assertEqual(llm._history[0]["content"], "15")
        messages = self.create.call_args.kwargs["messages"]
        self.assertEqual([m["role"] for m in messages],
                         ["system"] + ["user", "assistant"] * 5 + ["user"])

    def test_failed_and_empty_replies_leave_history_intact(self):
        llm.chat("first", self.client)
        before = llm._history.copy()
        self.create.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            llm.chat("timeout", self.client)
        self.create.side_effect = None
        for choices in ([], [Mock()]):
            if choices:
                choices[0].message.content = None
            self.create.return_value.choices = choices
            with self.assertRaises(llm.ChatError):
                llm.chat("invalid", self.client)
        self.assertEqual(llm._history, before)

    def test_stateless_call_and_clear(self):
        llm.chat("first", self.client)
        llm.chat("independent", self.client, use_history=False)
        self.assertEqual(len(self.create.call_args.kwargs["messages"]), 2)
        self.assertEqual(len(llm._history), 2)
        llm.clear_history()
        self.assertFalse(llm._history)

    def test_stream_requires_stop_and_successful_playback(self):
        archive = self.enterContext(patch.object(llm, "_archive"))
        from contextlib import nullcontext
        token = Mock(delta=Mock(content="Answer"), finish_reason=None)
        stop = Mock(delta=Mock(content=None), finish_reason="stop")
        chunks = [Mock(choices=[]), Mock(choices=[token])]
        self.create.side_effect = lambda **kw: nullcontext(iter(chunks))
        with self.assertRaises(llm.ChatError), llm.stream_chat("ask", self.client) as reply:
            list(reply)
        chunks.append(Mock(choices=[stop]))
        with self.assertRaises(RuntimeError), llm.stream_chat("ask", self.client) as reply:
            list(reply)
            raise RuntimeError("playback failed")
        self.assertFalse(llm._history)
        archive.append.assert_not_called()
        with llm.stream_chat("ask", self.client) as reply:
            self.assertEqual(list(reply), ["Answer"])
        archive.append.assert_called_once()
        self.assertEqual([m["content"] for m in llm._history], ["ask", "Answer"])
