from contextlib import nullcontext, redirect_stdout
from io import StringIO
from threading import Event
import unittest
from unittest.mock import Mock, patch

import numpy as np

from somi import dev, launch, llm, main, settings
from somi.tools.weather import Client, Place, Weather


class DeveloperTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(launch, "WINDOWS", False))
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(patch.object(settings, "get", side_effect=lambda s, k: str(settings.DEFAULTS[s][k])))
        self.enterContext(patch.object(main, "monitor_response", return_value=nullcontext(None)))
        self.enterContext(patch.object(main, "record_until_silence", return_value=np.ones(512)))
        self.enterContext(patch.object(main, "play"))
        self.enterContext(patch.object(main, "transcribe", return_value="What's the weather for today?"))
        self.enterContext(patch.object(launch, "configure_key"))
        self.enterContext(patch.object(llm, "get_llm_client", side_effect=AssertionError))
        weather = Weather(Client(), Place("Private Place"), False)
        self.enterContext(patch.object(Weather, "configured", return_value=weather))
        self.fetch = self.enterContext(patch("somi.tools.weather.client._fetch", side_effect=[
            {"results": [{"name": "Private Place", "feature_code": "PPL", "latitude": 12.345,
                          "longitude": 67.89}]}, OSError("private API details")]))
        self.tts = Mock()
        self.tts.synthesize.return_value = (b"audio", 24000)

    def run_app(self, *args):
        with patch("sys.argv", ["somi", *args]), patch.object(
            main, "main", side_effect=lambda: main.run_turn(self.tts)
        ) as listen:
            launch.main()
            listen.assert_called_once()
        self.assertEqual(self.fetch.call_count, 2)
        self.tts.synthesize.assert_called_once()
        return self.output.getvalue()

    def test_default_silent(self):
        self.assertEqual(self.run_app(), "")

    def test_dev_shows_route_across_threads_without_private_metadata(self):
        with self.assertLogs(main.logger, "INFO") as logs:
            text = self.run_app("--dev")
        for expected in ("You: What's the weather for today?", "Route: local weather",
                         "Location: resolved", "Weather failure: OSError", "First audio ready:",
                         "Somi: I couldn't get a reliable forecast"):
            self.assertIn(expected, text)
            self.assertNotIn(expected, str(logs.output))
        for secret in ("Private Place", "12.345", "private API details"):
            self.assertNotIn(secret, text)
        dev.show("You", "later session")
        self.assertEqual(text, self.output.getvalue())

    def test_cancelled_reader_is_silent(self):
        cancelled = Event()
        with dev.session(True):
            reader = dev.reader(lambda: dev.show("Tool", "late"), cancelled)
            cancelled.set()
            reader()
        self.assertNotIn("late", self.output.getvalue())
