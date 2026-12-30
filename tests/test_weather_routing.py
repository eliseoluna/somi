import unittest
from unittest.mock import Mock, patch

from somi import llm, settings
from somi.archive import Archive
from somi.tools import registry
from somi.tools.weather import Weather, Place
from somi.tools.weather.routing import WeatherTurn


class RoutingTests(unittest.TestCase):
    def setUp(self):
        self.home = Place("Oslo", country="NO")
        self.service = Weather(Mock(), self.home, False)
        self.lookup = self.enterContext(patch.object(self.service, "lookup", return_value="Sunny."))
        self.enterContext(llm.history_session(Archive(None, 0), False, weather=self.service))
        self.enterContext(patch.object(settings, "get", return_value="auto"))

    def test_shortcuts_and_history(self):
        with patch.object(llm, "get_llm_client") as client:
            with llm.stream_chat("What's the weather outside?") as stream:
                self.assertEqual(list(stream), ["Sunny."])
            self.lookup.assert_called_with(self.home, "now", "summary")
            llm.chat("What time is sunset tomorrow in Tokyo, Japan?")
            self.lookup.assert_called_with(Place("tokyo", country="japan"), "tomorrow", "sunset")
            llm.chat("How about Saturday?")
            self.lookup.assert_called_with(Place("tokyo", country="japan"), "saturday", "sunset")
            client.assert_not_called()
        self.assertNotIn("Oslo", str(llm._history))

    def test_scope_and_validation(self):
        turn = WeatherTurn(self.service, "Will I need a coat in London?")
        self.assertNotIn("weather", [s["function"]["name"] for s in registry.schemas()])
        self.assertIn("weather", [s["function"]["name"] for s in registry.schemas(turn)])
        for args in ({"url": "https://example.invalid"}, {"day": "never"}, {"city": "Paris"},
                     {"region": "Ohio"}, {"city": "London", "country": "UK"}):
            with self.assertRaises(ValueError):
                registry.invoke("weather", args, turn)
        self.lookup.assert_not_called()
        self.assertEqual(registry.invoke("weather", {"city": "London"}, turn), "Sunny.")
        self.lookup.assert_called_once_with(Place("london"), "now", "summary")

    def test_conversational_forecasts(self):
        for phrase in ("Could you check the weather tomorrow?", "Will it rain tomorrow?",
                       "What will the weather be like tomorrow?", "Do I need an umbrella tomorrow?"):
            with self.subTest(phrase=phrase):
                self.assertEqual(WeatherTurn(self.service, phrase).shortcut(), "Sunny.")
                self.lookup.assert_called_with(self.home, "tomorrow", "summary")

    def test_interrupt_does_not_replace_previous_location(self):
        llm.chat("What's the weather in London?")
        with self.assertRaises(RuntimeError), llm.stream_chat("Weather in Berlin") as stream:
            list(stream)
            raise RuntimeError("interrupted")
        llm.chat("And tomorrow?")
        self.lookup.assert_called_with(Place("london"), "tomorrow", "summary")
        llm.clear_history()
        self.assertIsNone(llm._weather_turn("auto", "And tomorrow?", True).shortcut())

    def test_off_and_unconfigured(self):
        self.assertIsNone(llm._weather_turn("off", "weather", True))
        with patch.object(settings, "get", return_value="False"):
            self.assertIsNone(Weather.configured())
        with patch.object(llm, "_weather", None):
            self.assertIsNone(llm._weather_turn("auto", "weather", True))
        self.lookup.assert_not_called()
