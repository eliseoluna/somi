import unittest
from unittest.mock import patch

import httpx

from somi.tools.weather import client
from somi.tools.weather.client import Client, Place


def place(region="Tokyo", country="JP", lat=35):
    return dict(name="Tokyo", admin1=region, country_code=country, latitude=lat,
                longitude=139, feature_code="PPLC")


class TransportTests(unittest.TestCase):
    def test_no_redirects_to_other_hosts(self):
        requests = []

        def redirect(request):
            requests.append(request)
            return httpx.Response(302, headers={"location": "https://example.invalid/"})

        transport = httpx.MockTransport(redirect)
        with patch.object(client.httpx, "Client", return_value=httpx.Client(transport=transport)) as factory:
            with self.assertRaises(OSError):
                Client().read(Place("Tokyo"), "now")
        self.assertEqual(len(requests), 1)
        self.assertEqual(requests[0].url.host, "geocoding-api.open-meteo.com")
        self.assertFalse(factory.call_args.kwargs["follow_redirects"])
        self.assertFalse(factory.call_args.kwargs["trust_env"])


class WeatherClientTests(unittest.TestCase):
    def setUp(self):
        self.api = Client()
        self.location = Place("Tokyo", country="JP")
        self.fetch = self.enterContext(patch.object(client, "_fetch"))

    def test_filter_and_reuse_bundled_data(self):
        data = {"timezone": "Asia/Tokyo", "daily": {"time": ["2026-12-29"]},
                "current": {"time": "2026-12-29T00:00"}, "hourly": {"time": ["2026-12-29T00:00"]}}
        self.fetch.side_effect = [{"results": [place(), place("Central Province", "PG", -9)]}, data]
        for period in ("now", "daily", "hourly"):
            self.assertEqual(self.api.read(self.location, period)[0], data)
        self.assertEqual(self.fetch.call_count, 2)
        search, forecast = self.fetch.call_args_list
        self.assertEqual(search.args[1]["countryCode"], "JP")
        self.assertEqual(forecast.args[1]["latitude"], 35)
        self.assertNotIn("name", forecast.args[1])

    def test_no_guess_or_forecast_on_ambiguous_location(self):
        self.fetch.return_value = {"results": [place(), place("Central Province", "PG", -9)]}
        self.assertIsNone(self.api.read(Place("Tokyo"), "now"))
        self.fetch.assert_called_once()

    def test_no_request_for_invalid_location(self):
        for city in ("", "https://example.invalid", "x" * 65, "12.345"):
            with self.assertRaises(ValueError):
                Place(city)
        self.fetch.assert_not_called()

    def test_timeout_does_not_disclose_location_and_is_backed_off(self):
        self.fetch.side_effect = OSError("private")
        for _ in range(2):
            with self.assertRaises(OSError):
                self.api.read(self.location, "now")
        self.fetch.assert_called_once()

    def test_malformed_forecast(self):
        self.fetch.side_effect = [{"results": [place()]}, {"timezone": "UTC"}]
        with self.assertRaises(OSError):
            self.api.read(self.location, "daily")
