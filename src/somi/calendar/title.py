import re
import unicodedata

_URL_OR_EMAIL_RE = re.compile(
    r"(?i)\b(?:https?://\S*|www\.\S*|[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b)"
)
_MAX_LENGTH = 64
_FALLBACK = "Untitled event"


def spoken_title(value: str) -> str:
    """Return a safe, speakable title of at most 64 characters."""
    if not isinstance(value, str):
        return _FALLBACK
    text = "".join(
        " " if ch.isspace() else ch
        for ch in value
        if ch.isspace() or unicodedata.category(ch) not in ("Cc", "Cf")
    )
    text = " ".join(_URL_OR_EMAIL_RE.sub(" ", text).split())
    if len(text) > _MAX_LENGTH:
        head = text[:_MAX_LENGTH]
        if not text[_MAX_LENGTH].isspace():
            head = head.rsplit(" ", 1)[0] if " " in head else head
        text = head.rstrip()
    return text if any(ch.isalnum() for ch in text) else _FALLBACK
