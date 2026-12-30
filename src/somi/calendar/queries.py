"""Closed grammar for user-directed calendar reads. Never parse model output."""

from dataclasses import dataclass
import re

from somi.reminders.duration import parse_duration

WEEKDAYS = "monday tuesday wednesday thursday friday saturday sunday".split()
_DAY = rf"today|tomorrow|(?:this|next) (?:week|month)|(?:next |this )?(?:{'|'.join(WEEKDAYS)})"
_WHEN = re.compile(
    rf"(?:(?:on |for )?(?P<day>{_DAY})\b)?"
    r"(?:\s*(?:this |in the )?(?P<period>morning|afternoon|evening))?"
)
_NEXT = (
    r"(?:what's|what is|when's|when is|what time is|tell me|show me) "
    r"(?:my |the )?next (?:appointment|meeting|event|on my (?:calendar|schedule))"
)
_SCHEDULE = (
    r"(?:what(?:'s| is| was(?= .*next (?:month|week)\b)) (?:on|in) my (?:google )?(?:calendar|schedule|agenda)"
    r"|what(?:'s| is) my (?:calendar|schedule|agenda)"
    r"|what does my (?:calendar|schedule|day) look like"
    r"|what(?:'s| is) (?:scheduled|planned)"
    r"|(?:read|show|list|check)(?: me)? my (?:calendar|schedule|agenda|appointments|meetings|events)"
    r"|what (?:appointments|events|meetings) do i have"
    r"|do i have (?:anything(?: scheduled| on my calendar)?|any (?:appointments|events|meetings))"
    rf"|what do i have(?: scheduled| on my calendar|(?= (?:{_DAY})\b)))"
)
_FREE = r"(?:am i (?:free|available|busy)|when am i (?:free|available)|what(?:'s| is) my availability)"

_PRIVATE = re.compile(
    r"\b(?:calendar|appointments?|my agenda|my schedule|my availability|my meetings?|"
    r"my events?|am i (?:free|available|busy)|(?:schedule|book|move|cancel|reschedule|"
    r"delete|add|create|change|update) .*\b(?:meeting|event|lunch|dinner)|"
    r"find (?:me )?.*free (?:hour|minute))\b"
)


@dataclass(frozen=True)
class Query:
    kind: str
    day: str = ""
    period: str = ""
    minutes: int = 0


def parse(text: str, previous: Query | None = None) -> Query | None:
    words = " ".join(text.casefold().replace("’", "'").replace(",", " ").split()).strip(".?! ")
    words = re.sub(r"^(?:please |(?:can|would|could) you )+| please$", "", words)
    words = re.sub(r"\b(\d+)-(?=minutes?|hours?)", r"\1 ", words)
    follow = re.fullmatch(r"(?:and )?(?:(?:what about|how about|check(?: for| about)?) )?(.+)", words)
    if previous and follow:
        when = _WHEN.fullmatch(follow[1])
        if when and (when["day"] or when["period"]):
            return Query(previous.kind, when["day"] or previous.day or "today",
                         when["period"] or previous.period, previous.minutes)
        if re.match(r"(?:cancel it|move it|reschedule it|delete it|book it|who's attending|where is it|"
                    r"what time (?:is it at|does it start)|when does it end|repeat that)\b", words):
            return Query("help")

    for kind, pattern in (("next", _NEXT), ("free", _FREE), ("schedule", _SCHEDULE)):
        match = re.fullmatch(pattern + r"(?: (.*))?", words)
        if match:
            when = _WHEN.fullmatch(match[1] or "")
            if not when:
                return Query("help")
            day = when["day"] or ("" if kind == "next" and not when["period"] else "today")
            return Query(kind, day, when["period"] or "")

    slot = re.fullmatch(r"find(?: me)? (.+?) (hours?|minutes?)(?: free| available| slot)?(?: (.*))?", words)
    if slot:
        amount = " ".join(word for word in slot[1].split() if word not in ("free", "available"))
        amount = re.sub(r"^(?:a|an) (?=\w)", "", amount)
        when = _WHEN.fullmatch(slot[3] or "")
        try:
            seconds = parse_duration(f"{amount} {slot[2]}")
        except ValueError:
            return Query("help")
        if not when or seconds % 60 or not 60 <= seconds <= 86400:
            return Query("help")
        return Query("slot", when["day"] or "today", when["period"] or "", seconds // 60)

    if _PRIVATE.search(words):
        return Query("help")
    return None
