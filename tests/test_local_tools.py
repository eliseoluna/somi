from datetime import datetime, timezone
import unittest
from unittest.mock import patch

from somi import llm
from somi.pipeline import spoken_sentences
from somi.tools import registry
from somi.tools.clock import days_until
from somi.tools.local import local_reply


class LocalToolsTests(unittest.TestCase):
    def setUp(self):
        llm.clear_history()
        self.addCleanup(llm.clear_history)

    def test_shortcuts_do_not_create_client(self):
        with patch.object(llm.settings, "get", return_value="auto"), patch.object(llm, "get_llm_client") as api:
            for text, expected in (
                ("What's 18 percent of 245?", "44.1"),
                ("What is 18% of 245?", "44.1"),
                ("Calculate 500 divided by 7.", "71.428571"),
                ("What’s 6 plus 2 times 3?", "12"),
                ("Convert 72 degrees Fahrenheit to Celsius.", "22.222222 degrees Celsius"),
                ("What's 1 mile in feet?", "5280 feet"),
                ("What time is it in Tokyo?", "It's"),
                ("What's today's date?", "Today is"),
                ("How many days until Christmas?", "day"),
                ("What is 1 / 0?", "can't calculate"),
            ):
                with self.subTest(text=text), llm.stream_chat(text) as chunks:
                    self.assertIn(expected, "".join(chunks))
            self.assertIn("4", llm.chat("2 + 2"))
            api.assert_not_called()

    def test_spoken_decimals_preserve_original_answers_in_history(self):
        with patch.object(llm.settings, "get", return_value="local"):
            for text, raw, spoken in (
                ("What's 18 percent of 245?", "44.1", "The answer is 44 point one."),
                ("Convert 72 degrees Fahrenheit to Celsius.", "22.222222",
                 "That's about 22 point two two degrees Celsius."),
            ):
                with llm.stream_chat(text) as stream:
                    self.assertEqual(list(spoken_sentences(stream)), [spoken])
                self.assertIn(raw, llm._history[-1]["content"])

    def test_interrupted_local_turn_is_not_saved(self):
        with patch.object(llm.settings, "get", return_value="local"):
            with self.assertRaises(RuntimeError), llm.stream_chat("What time is it?") as stream:
                list(stream)
                raise RuntimeError("playback")
        self.assertFalse(llm._history)

    def test_ambiguous_requests_fall_through(self):
        for text in ("What is 2 times 3 and why?", "How many days until my trip?",
                     "What time is it in Springfield?", "2019-01-01", "Convert 3 euros to dollars"):
            self.assertIsNone(local_reply(text))

    def test_modes(self):
        with patch.object(llm.settings, "get", return_value="http://localhost"):
            self.assertEqual(llm._options("auto"), {})
            self.assertEqual(llm._options("local"), {})
            self.assertEqual(llm._options("off"), {})
            self.assertIsNone(llm._local_answer("off", "2+2"))
            self.assertEqual(len(llm._options("enabled")["tools"]), 4)
            self.assertNotIn("extra_body", llm._options("enabled"))

    def test_annual_dates_and_leap_years(self):
        now = datetime(2024, 12, 26, tzinfo=timezone.utc)
        self.assertEqual(days_until("12-25", "UTC", now=now), 364)
        self.assertEqual(days_until("12-26", "UTC", now=now), 0)
        self.assertEqual(days_until("02-29", "UTC", now=now), 1160)

    def test_registered_handlers(self):
        self.assertEqual(registry.invoke("calculate", {"expression": "18/100*245"}), "44.1")
        self.assertIn(" at ", registry.invoke("current_time", {"zone": "Asia/Tokyo"}))
        self.assertEqual(registry.invoke("convert", {"source": "kg", "target": "lb", "value": "1"}), "2.204623")
        with self.assertRaises(ValueError):
            registry.invoke("current_time", {"now": "2020-01-01"})
