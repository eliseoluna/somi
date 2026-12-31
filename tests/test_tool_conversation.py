from contextlib import nullcontext
from datetime import UTC, datetime, time, timedelta
import unittest
from unittest.mock import Mock, patch

import httpx
import numpy as np

from somi import dev, llm, main
from somi.archive import Archive
from somi.calendar import Event, TimeRange, google, voice
from somi.tools.weather import Place, Weather


class ToolConversationTests(unittest.TestCase):
    def setUp(self):
        self.weather = Weather(Mock(), Place("Oslo"), False)
        self.lookup = self.enterContext(patch.object(self.weather, "lookup", return_value="Sunny."))
        self.enterContext(llm.history_session(Archive(None, 0), False, weather=self.weather))
        self.client = self.enterContext(patch.object(llm, "get_llm_client", side_effect=AssertionError))
        self.enterContext(patch.object(voice, "sys", platform="win32"))
        self.enterContext(patch.object(voice.settings, "get", return_value="local"))
        self.enterContext(patch.object(main, "record_until_silence", return_value=np.ones(1)))
        self.enterContext(patch.object(main, "monitor_response", return_value=nullcontext(None)))
        self.play = self.enterContext(patch.object(main, "play"))
        self.tts = Mock()
        self.tts.synthesize.return_value = (b"voice", 24000)
        self.google = self.enterContext(patch.object(voice, "GoogleCalendar"))
        self.read = self.google.return_value.events
        tomorrow = datetime.now().date() + timedelta(days=1)
        start = datetime.combine(tomorrow, time(14)).astimezone(UTC)
        self.meeting = Event(occurrence_id="id", title="Private meeting",
                             when=TimeRange(start, start + timedelta(hours=1)))
        self.read.return_value = [self.meeting]

    def talk(self, *phrases):
        with patch.object(main, "transcribe", side_effect=[*phrases, "stop"]):
            main.conversation(self.tts, 5)
        self.client.assert_not_called()

    def test_schedule_to_free_time_to_weather(self):
        with dev.session(True), patch("builtins.print") as output:
            self.talk("Do I have anything going on tomorrow?", "Am I free afterwards?",
                      "What's the weather going to be like then?")
        self.assertEqual(self.read.call_count, 2)
        self.assertEqual(self.read.call_args.args[0].start, self.meeting.when.end)
        self.google.assert_called_with(include_titles=False)
        self.lookup.assert_called_once_with(self.weather.home, at=self.meeting.when.end)
        self.assertNotIn("Private", str(output.call_args_list))
        self.assertIn("3:00 PM", str(self.tts.synthesize.call_args_list))
        self.assertEqual(llm._history, [])

    def test_weather_after_single_event_uses_its_start(self):
        self.talk("When's my next appointment?", "Will it rain then?")
        self.lookup.assert_called_once_with(self.weather.home, at=self.meeting.when.start)

    def test_end_time_follow_up_needs_no_second_calendar_read(self):
        self.talk("When's my next appointment?", "What time does it end?", "Will it rain then?")
        self.read.assert_called_once()
        self.lookup.assert_called_once_with(self.weather.home, at=self.meeting.when.end)

    def test_disabled_weather_never_calls_service(self):
        with patch.object(llm, "_weather", None):
            self.talk("What's on my calendar tomorrow?", "Will it rain then?")
        self.lookup.assert_not_called()
        self.assertIn("Enable weather", str(self.tts.synthesize.call_args_list))

    def test_expired_google_grant_prompts_reconnect_without_using_event_context(self):
        saved = '{"client_id":"example.apps.googleusercontent.com","client_secret":"synthetic","refresh_token":"saved"}'
        respond = Mock(return_value=httpx.Response(
            400, json={"error": "invalid_grant", "error_description": "private detail"}
        ))
        client = httpx.Client(transport=httpx.MockTransport(respond))
        with (
            patch.object(voice, "GoogleCalendar", google.GoogleCalendar),
            patch.object(google.credentials, "read", return_value=saved),
            patch.object(google.httpx, "Client", return_value=client),
        ):
            self.talk("When's my next appointment?", "Will it rain then?")

        respond.assert_called_once()
        self.assertEqual(str(respond.call_args.args[0].url), google.TOKEN)
        spoken = str(self.tts.synthesize.call_args_list)
        self.assertIn("calendar connect", spoken)
        self.assertIn("Which hour", spoken)
        self.assertNotIn("private detail", spoken)
        self.lookup.assert_not_called()

    def test_failed_availability_clears_event_time_and_calendar_can_retry(self):
        self.read.side_effect = [[self.meeting], OSError("private detail"), [self.meeting]]
        self.talk("When's my next appointment?", "Am I free afterwards?",
                  "Will it rain then?", "When's my next appointment?", "Will it rain then?")

        self.lookup.assert_called_once_with(self.weather.home, at=self.meeting.when.start)
        spoken = str(self.tts.synthesize.call_args_list)
        self.assertIn("Check your connection and try again", spoken)
        self.assertIn("Which hour", spoken)
        self.assertNotIn("You're free", spoken)
        self.assertNotIn("private detail", spoken)

    def test_weather_outage_can_recover_after_a_fresh_calendar_request(self):
        weather = Weather(Mock(), self.weather.home, False)
        weather.client.read.side_effect = [OSError("private detail"), ({}, 0, False)]
        with patch.object(llm, "_weather", weather), patch("somi.tools.weather.describe",
                                                          return_value="Sunny.") as describe:
            self.talk("When's my next appointment?", "Will it rain then?",
                      "When's my next appointment?", "Will it rain then?")

        self.assertEqual(weather.client.read.call_count, 2)
        describe.assert_called_once_with({}, "now", "summary", False, at=self.meeting.when.start)
        spoken = str(self.tts.synthesize.call_args_list)
        self.assertIn("couldn't get a reliable forecast", spoken)
        self.assertIn("Sunny.", spoken)
        self.assertNotIn("private detail", spoken)

    def test_no_guess_after_multiple_events(self):
        self.read.return_value = [self.meeting, Event(occurrence_id="two", when=self.meeting.when)]
        self.talk("Anything planned tomorrow?", "Am I free after that?", "Weather then?")
        self.assertEqual(self.read.call_count, 1)
        self.lookup.assert_not_called()
        self.assertIn("Which event", str(self.tts.synthesize.call_args_list))

    def test_new_wake_cannot_reuse_private_time(self):
        self.talk("What's on my calendar tomorrow?")
        self.talk("Weather then?")
        self.lookup.assert_not_called()

    def test_interrupted_speech_never_publishes_time(self):
        self.play.side_effect = [main.Interrupted(np.ones(1)), None, None]
        self.talk("What's on my calendar tomorrow?", "Weather then?")
        self.lookup.assert_not_called()

    def test_ambiguous_outlook_uses_recent_weather_only_for_current_wake(self):
        self.talk("Weather in London?", "What's tomorrow looking like?")
        self.lookup.assert_called_with(Place("london"), "tomorrow", "summary")
        self.read.assert_not_called()
        self.talk("What's tomorrow looking like?", "Am I free that day?")
        self.assertEqual(self.read.call_count, 2)

    def test_topic_change_drops_event(self):
        self.talk("What's on my calendar tomorrow?", "Weather in Oslo?", "Am I free afterwards?")
        self.assertEqual(self.read.call_count, 1)
        self.lookup.assert_called_once_with(Place("oslo"), "now", "summary")
