"""One wake session's calendar routing. No titles or transcripts in context."""

from dataclasses import dataclass, field
import sys

from somi import settings
from somi.tts import remote

from .answers import Focus, answer
from .google import GoogleCalendar
from .manager import CalendarManager
from .queries import Query, parse


@dataclass
class VoiceCalendar:
    previous: Query | None = None
    focus: Focus = field(default_factory=Focus)

    def clear(self):
        self.previous = None
        self.focus = Focus()

    def route(self, text: str, *, weather_active=False):
        query = parse(text, self.previous, weather_active=weather_active)
        prior = self.focus
        self.clear()
        return CalendarTurn(query, prior) if query else None


@dataclass
class CalendarTurn:
    query: Query
    prior: Focus
    result: Focus = field(default_factory=Focus)

    def chunks(self, tts, weather):
        # Executed by the interruptible pipeline reader. Never mutate session
        # state here, as a cancelled lookup may outlive the foreground turn.
        query = self.query
        if query.kind == "help":
            yield "I didn't check your calendar. I can only read it. Try asking what's on my calendar next week."
        elif settings.get("tools", "mode") not in ("auto", "enabled", "local"):
            yield "Calendar tools are disabled."
        elif tts is remote:
            yield "Use local speech to hear your calendar privately."
        elif sys.platform != "win32":
            yield "Calendar access currently requires Windows."
        elif query.kind == "weather":
            if self.prior.instant is None:
                yield "Which hour do you mean? I need a single appointment or opening."
            elif not weather or not weather.home:
                yield "Enable weather and set a home city to check that hour."
            else:
                yield weather.lookup(weather.home, at=self.prior.instant)
        else:
            provider = GoogleCalendar(include_titles=query.kind in ("schedule", "next"))
            yield answer(query, CalendarManager(provider), prior=self.prior, focus=self.result)
