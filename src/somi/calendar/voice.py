"""One wake session's calendar routing. No titles or transcripts in context."""

from dataclasses import dataclass
import sys

from somi import settings
from somi.tts import remote

from .answers import answer
from .google import GoogleCalendar
from .manager import CalendarManager
from .queries import Query, parse


@dataclass
class VoiceCalendar:
    previous: Query | None = None

    def route(self, text: str) -> Query | None:
        query = parse(text, self.previous)
        self.previous = None
        return query

    def chunks(self, query: Query, tts):
        # Executed by the interruptible pipeline reader. Never mutate session
        # state here, as a cancelled lookup may outlive the foreground turn.
        if query.kind == "help":
            yield "I didn't check your calendar. I can only read it. Try asking what's on my calendar next week."
        elif settings.get("tools", "mode") not in ("auto", "enabled", "local"):
            yield "Calendar tools are disabled."
        elif tts is remote:
            yield "Use local speech to hear your calendar privately."
        elif sys.platform != "win32":
            yield "Calendar access currently requires Windows."
        else:
            provider = GoogleCalendar(include_titles=query.kind in ("schedule", "next"))
            yield answer(query, CalendarManager(provider))
