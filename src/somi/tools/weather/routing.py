"""Keep weather permissions and location context scoped to the current turn."""

from dataclasses import dataclass
import re
from time import monotonic
from somi import dev

from .client import Place
from .forecast import DAYS, DETAILS

_DAY = "|".join(DAYS + ["this weekend", "right now", "tonight"])
_QUERY = re.compile(
    r"(?:(?:what(?:'s| is)|how(?:'s| is)|tell me|give me|what time is) (?:the )?)?"
    r"(?P<kind>weather(?: forecast)?|forecast|temperature|sunrise|sunset|uv index|wind speed)"
    r"(?: outside| here)?(?: (?:like|looking))?"
)
_FOLLOW = re.compile(rf"(?:and |how about |what about |check (?:for |about )?)?({_DAY})")
_DETAIL = {"sunset": "sunset", "sunrise": "sunrise", "uv index": "uv", "wind speed": "wind"}


@dataclass(frozen=True)
class Context:
    place: Place
    detail: str
    expires: float


class WeatherTurn:
    def __init__(self, service, text, previous=None):
        self.service = service
        self.text = " ".join(text.casefold().replace("’", "'").split()).rstrip(".?!")
        self.previous = previous if previous and previous.expires > monotonic() else None
        self.completed = None

    def _lookup(self, place, day, detail):
        answer = self.service.lookup(place, day, detail)
        if place:
            self.completed = Context(place, detail, monotonic() + 120)
        return answer

    def request(self, day="now", detail="summary", city="", region="", country=""):
        """Only the original transcript can supply a new location."""
        if day not in DAYS or detail not in DETAILS:
            raise ValueError("Unsupported forecast.")
        if not city and (region or country):
            raise ValueError("Missing city.")
        if city:
            for value in (city, region, country):
                if len(value.split()) > 4 or (value and not re.search(
                    r"(?<!\w)" + re.escape(value.casefold().replace("’", "'")) + r"(?!\w)", self.text
                )):
                    raise ValueError("Location not in request.")
            place = Place(city.casefold(), region.casefold(), country.casefold())
        else:
            local = re.search(r"\b(here|home|outside|local)\b", self.text)
            place = self.previous.place if self.previous and not local else self.service.home
        return self._lookup(place, day, detail)

    def shortcut(self):
        query = re.sub(r"^(?:please,? |(?:could|can|would|will) you )+|,? please$", "", self.text)
        query = re.sub(r"^(?:check|look up|tell me about) (?:the )?(?!(?:for|about) )", "", query)
        query = re.sub(r"^(?:what(?:'s| is) (?:the )?weather going to be like|"
                       r"what will (?:the )?weather be like|what does the weather look like|"
                       r"how(?:'s| is) the weather looking|how hot is it|how cold is it)\b", "weather", query)
        query = re.sub(r"^(?:will it rain|is it going to rain|do i need an umbrella|"
                       r"what(?:'s| is) the chance of rain)\b", "forecast", query)
        outlook = re.fullmatch(rf"(?:what(?:'s| is) ({_DAY}) looking like|what does ({_DAY}) look like)", query)
        if outlook and self.previous and _day(outlook[1] or outlook[2]) in DAYS:
            dev.show("Route", "local weather follow-up")
            return self._lookup(self.previous.place, _day(outlook[1] or outlook[2]), "summary")
        follow = _FOLLOW.fullmatch(query)
        if follow and self.previous:
            day = follow[1]
            if day == "tonight" or self.previous.detail == "hourly":
                return None
            dev.show("Route", "local weather follow-up")
            return self._lookup(self.previous.place, _day(day), self.previous.detail)

        day = "now"
        suffix = re.search(rf" (?:for |on )?({_DAY})$", query)
        if suffix:
            day = _day(suffix[1])
            query = query[:suffix.start()]
        head, separator, location = query.partition(" in ")
        if separator and not location:
            return None
        before = re.search(rf" (?:for |on )?({_DAY})$", head)
        if before:
            day = _day(before[1])
            head = head[:before.start()]
        match = _QUERY.fullmatch(head)
        if not match or day == "tonight":
            return None
        if match["kind"] == "forecast" and not before and not suffix:
            day = "today"
        if location:
            # Send only short place names, never an arbitrary trailing clause.
            if re.search(r"\b(and|or|for|with|at|if|when|during|then|my|on|this)\b", location):
                return None
            parts = [part.strip() for part in location.split(",")]
            if len(parts) > 3 or any(not p or len(p.split()) > 4 for p in parts):
                return None
            try:
                place = Place(parts[0], parts[1] if len(parts) == 3 else "",
                              parts[-1] if len(parts) > 1 else "")
            except ValueError:
                return None
        else:
            place = self.service.home
        dev.show("Route", "local weather")
        return self._lookup(place, day, _DETAIL.get(match["kind"], "summary"))


def _day(day):
    return {"this weekend": "weekend", "right now": "now"}.get(day, day)
