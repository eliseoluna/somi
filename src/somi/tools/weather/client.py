"""Open-Meteo transport and in-memory location/forecast caches."""

from dataclasses import dataclass
from datetime import date
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

from somi import dev
from .cache import Cache

_SEARCH = "https://geocoding-api.open-meteo.com/v1/search"
_FORECAST = "https://api.open-meteo.com/v1/forecast"


@dataclass(frozen=True)
class Place:
    city: str
    region: str = ""
    country: str = ""

    def __post_init__(self):
        for field in (self.city, self.region, self.country):
            if len(field) > 64 or any(not (c.isalpha() or c in " .-'’") for c in field):
                raise ValueError("Invalid location.")
        if not any(c.isalpha() for c in self.city):
            raise ValueError("Missing city.")


def _fetch(url, params):
    dev.show("API", "Open-Meteo geocoding" if url == _SEARCH else "Open-Meteo forecast")
    try:
        with httpx.Client(timeout=4, trust_env=False, follow_redirects=False) as client:
            response = client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict) or data.get("error"):
                raise ValueError
            return data
    except (httpx.HTTPError, ValueError) as exc:
        dev.show("API failure", f"HTTP {exc.response.status_code}"
                 if isinstance(exc, httpx.HTTPStatusError) else type(exc).__name__)
        raise OSError("Weather service unavailable.") from None


def number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError("Invalid weather value.")
    return value


def _resolve(place):
    params = {"name": place.city, "count": 50, "language": "en"}
    if len(place.country) == 2:
        params["countryCode"] = place.country.upper()
    results = _fetch(_SEARCH, params).get("results", [])
    matches = set()
    for row in results:
        if not row.get("feature_code", "").startswith("PPL"):
            continue
        if row["name"].casefold() != place.city.casefold():
            continue
        if place.region and place.region.casefold() != row.get("admin1", "").casefold():
            continue
        if place.country and place.country.casefold() not in (
            row.get("country_code", "").casefold(), row.get("country", "").casefold()
        ):
            continue
        matches.add((number(row["latitude"], -90, 90), number(row["longitude"], -180, 180)))
    return matches.pop() if len(matches) == 1 else None


def _forecast(coords):
    data = _fetch(_FORECAST, {
        "latitude": coords[0], "longitude": coords[1], "timezone": "auto", "forecast_days": 8,
        "current": "temperature_2m,apparent_temperature,weather_code,wind_speed_10m",
        "daily": "temperature_2m_max,temperature_2m_min,weather_code,precipitation_probability_max,"
                 "sunrise,sunset,uv_index_max,wind_speed_10m_max",
        "hourly": "temperature_2m,precipitation_probability,weather_code,wind_speed_10m",
    })
    try:
        ZoneInfo(data["timezone"])
        for section in ("current", "daily", "hourly"):
            if not isinstance(data[section], dict) or not data[section]["time"]:
                raise ValueError
        date.fromisoformat(data["daily"]["time"][0])
    except (ValueError, TypeError, IndexError, KeyError, ZoneInfoNotFoundError):
        raise OSError("Invalid forecast.") from None
    return data


class Client:
    def __init__(self, minutes=10):
        if not 1 <= minutes <= 60:
            raise ValueError("weather.cache_minutes must be between 1 and 60.")
        self.minutes = minutes
        self.places = Cache()
        self.forecasts = Cache()

    def read(self, place, period):
        key = (place.city.casefold(), place.region.casefold(), place.country.casefold())
        coords, _, _ = self.places.get(key, lambda: _resolve(place), math.inf)
        if coords is None:
            return None
        dev.show("Location", "resolved")
        # A single forecast covers all periods. A current request refreshes
        # the shared entry sooner than a request for a future day.
        ttl = {"now": self.minutes, "hourly": 30, "daily": 60}[period] * 60
        return self.forecasts.get(coords, lambda: _forecast(coords), ttl, stale=1800)
