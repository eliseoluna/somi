from contextlib import nullcontext
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from somi import launch, llm
from somi.archive import Archive


class HistorySessionTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(launch, "WINDOWS", False))
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(launch.settings, "config_dir", return_value=root))
        self.days = "0"
        self.enterContext(patch.object(launch.settings, "get", side_effect=lambda section, key:
            self.days if section == "history" else launch.settings.DEFAULTS[section][key]))
        self.key = self.enterContext(patch.object(launch, "configure_key"))
        self.listen = self.enterContext(patch("somi.main.main"))
        self.archive = Archive(root / "history.sqlite3", 7)
        self.client = Mock()
        self.create = self.client.chat.completions.create
        self.create.return_value.choices = [Mock()]
        self.create.return_value.choices[0].message.content = "answer"
        self.enterContext(patch.object(llm, "time", return_value=100))

    def run_app(self, *flags):
        with patch("sys.argv", ["somi", *flags]):
            launch.main()

    def test_default_does_not_create_database(self):
        self.listen.side_effect = lambda: llm.chat("question", self.client)
        self.run_app()
        self.assertFalse(self.archive.path.exists())

    def test_recall_is_explicit_bounded_and_never_rearchives_old_turns(self):
        self.days = "7"
        for i in range(7):
            self.archive.append(str(i), "reply", i)
        self.listen.side_effect = lambda: llm.chat("new", self.client)
        self.run_app()
        self.assertEqual(len(self.create.call_args.kwargs["messages"]), 2)
        self.run_app("--recall-history")
        messages = self.create.call_args.kwargs["messages"]
        self.assertEqual([m["content"] for m in messages[1::2]], ["3", "4", "5", "6", "new", "new"])
        self.assertEqual(len(self.archive.recent(20, 100)), 9)
        self.assertFalse(llm._history)

    def test_clear_when_disabled_needs_no_key_or_audio(self):
        self.archive.append("old", "reply", 0)
        self.run_app("--clear-history")
        self.assertEqual(self.archive.recent(5, 100), [])
        self.key.assert_not_called()
        self.listen.assert_not_called()

    def test_disabled_recall_and_invalid_settings_fail_before_login(self):
        with patch("sys.stderr"):
            for value in ("0", "-1", "366", "true"):
                self.days = value
                with self.assertRaises(SystemExit):
                    self.run_app("--recall-history")
        self.key.assert_not_called()
        self.listen.assert_not_called()

    def test_stateless_calls_and_failed_writes(self):
        with llm.history_session(self.archive, False):
            llm.chat("private", self.client, use_history=False)
            with (
                patch.object(self.archive, "append", side_effect=sqlite3.Error("private")),
                self.assertLogs(llm.__name__) as log,
            ):
                self.assertEqual(llm.chat("private", self.client), "answer")
            self.assertNotIn("private", str(log.output))
            self.assertEqual(len(llm._history), 2)
        self.assertEqual(self.archive.recent(5, 100), [])

    def test_completed_session_turns_are_published_without_recalled_rows(self):
        self.archive.append("earlier", "saved", 1)
        publish = Mock()
        with llm.history_session(self.archive, True, publish_turn=publish):
            llm.chat("isolated", self.client, use_history=False)
            llm.chat("current", self.client)
        publish.assert_called_once_with("current", "answer")

    def test_only_selected_facts_reach_provider_and_only_during_launch(self):
        self.days = "7"
        path = self.archive.path.with_name("facts.toml")
        path.write_text('city = "Oslo"\nfood = "waffles"', encoding="utf8")
        self.listen.side_effect = lambda: llm.chat("question", self.client)
        self.run_app("--fact", "city")
        messages = self.create.call_args.kwargs["messages"]
        self.assertNotIn("Oslo", messages[0]["content"])
        self.assertEqual(json.loads(messages[-1]["content"]),
                         {"facts": {"city": "Oslo"}, "request": "question"})
        self.assertEqual(self.archive.recent(5, 100), [("question", "answer")])
        self.run_app("--recall-history")
        self.assertNotIn("Oslo", str(self.create.call_args))
        self.assertNotIn("waffles", str(self.create.call_args))

    def test_streaming_style_and_stateless_privacy(self):
        chunk = Mock(choices=[Mock(delta=Mock(content="answer"), finish_reason="stop")])
        self.create.return_value = nullcontext([chunk])
        with llm.history_session(self.archive, False, style="Use metric units.", facts={"city": "Oslo"}):
            with llm.stream_chat("question", self.client) as stream:
                self.assertEqual(list(stream), ["answer"])
            messages = self.create.call_args.kwargs["messages"]
            self.assertIn("Use metric units.", messages[0]["content"])
            self.assertIn("Oslo", messages[-1]["content"])
            self.assertNotIn("Oslo", str(llm._history))
            with llm.stream_chat("independent", self.client, use_history=False) as stream:
                list(stream)
            self.assertNotIn("Oslo", str(self.create.call_args))

    def test_bad_facts_ignored_unless_requested(self):
        self.archive.path.with_name("facts.toml").write_text("invalid toml")
        with self.assertRaises(SystemExit):
            self.run_app("--fact", "city")
        self.key.assert_not_called()
        self.run_app()
        self.listen.assert_called_once()

    def test_changed_endpoint_rejected_before_client_creation(self):
        with llm.history_session(self.archive, False, facts={"city": "Oslo"}):
            with patch.object(llm.settings, "get", return_value="https://example.invalid"), self.assertRaises(llm.ChatError):
                llm.get_llm_client()
