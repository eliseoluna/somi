"""Opt-in weather service. No location inference or persistent storage."""

from dataclasses import dataclass
from zoneinfo import ZoneInfoNotFoundError

from somi import dev, settings
from .client import Client, Place
from .forecast import DAYS, DETAILS, describe


@dataclass
class Weather:
    client: Client
    home: Place | None
    imperial: bool

    @classmethod
    def configured(cls):
        enabled = str(settings.get("weather", "enabled")).strip().lower()
        if enabled == "false":
            return None
        if enabled != "true":
            raise ValueError("weather.enabled must be true or false.")
        city, region, country = (settings.get("weather", key).strip()
                                 for key in ("city", "region", "country"))
        home = Place(city, region, country) if city else None
        units = settings.get("personality", "units").strip().lower()
        imperial = units == "imperial" or (units == "default" and country.upper() == "US")
        return cls(Client(int(settings.get("weather", "cache_minutes"))), home, imperial)

    def lookup(self, place, day="now", detail="summary", *, at=None):
        if day not in DAYS or detail not in DETAILS:
            raise ValueError("Unsupported forecast.")
        if not place:
            dev.show("Location", "missing")
            return "Which city and country should I check?"
        period = "daily"
        if detail == "hourly" or at is not None:
            period = "hourly"
        elif day == "now" and detail in ("summary", "wind"):
            period = "now"
        try:
            result = self.client.read(place, period)
            if result is None:
                dev.show("Location", "ambiguous or no match")
                return "I couldn't identify a single city. Please repeat the request with the city, region and country."
            data, age, stale = result
            dev.show("Forecast", f"{period}, {int(age)} seconds old" + (" (stale)" if stale else ""))
            answer = describe(data, day, detail, self.imperial, at=at)
            if stale:
                notice = f"I couldn't refresh the forecast. This update is {int(age // 60)} minutes old."
                if isinstance(answer, str):
                    return f"{notice} {answer}"
                return {"warning": notice, "forecast": answer}
            return answer
        except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, ZoneInfoNotFoundError) as exc:
            dev.show("Weather failure", type(exc).__name__)
            return "I couldn't get a reliable forecast right now."
