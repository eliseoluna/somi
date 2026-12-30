"""Sentence splitting for speech playback."""

import re

_ENDINGS = ".!?…"
_CLOSERS = "\"')]}»”’*"
_OPENERS = "\"'“‘([{«"

_ALWAYS_ABBREV = {
    "mr.", "mrs.", "ms.", "mx.", "dr.", "prof.", "rev.", "hon.", "gen.",
    "col.", "capt.", "lt.", "sgt.", "gov.", "sen.", "rep.", "pres.", "supt.",
    "fr.", "br.", "maj.", "adm.", "cmdr.", "st.", "mt.", "messrs.", "mmes.",
    "msgr.", "e.g.", "i.e.", "vs.", "cf.", "a.k.a.",
}

_CONTEXT_ABBREV = {
    "etc.", "inc.", "ltd.", "co.", "corp.", "dept.", "fig.", "no.", "vol.",
    "pp.", "p.", "ch.", "jr.", "sr.", "al.", "a.m.", "p.m.", "approx.",
    "est.", "ed.", "eds.", "trans.", "misc.", "u.s.", "u.k.",
}


def _token_before_dot(s: str, dot: int) -> str:
    start = dot
    while start > 0:
        ch = s[start - 1]
        if ch.isalpha():
            start -= 1
        elif ch == "." and start >= 2 and s[start - 2].isalpha():
            start -= 1
        else:
            break
    return s[start:dot + 1]


def _next_char(s: str, pos: int) -> str:
    while pos < len(s) and (s[pos].isspace() or s[pos] in _OPENERS):
        pos += 1
    return s[pos] if pos < len(s) else ""


def _is_abbrev(s: str, dot: int, after: int) -> bool:
    token = _token_before_dot(s, dot)
    low = token.lower()
    if low in _ALWAYS_ABBREV:
        return True
    nxt = _next_char(s, after)
    if low in _CONTEXT_ABBREV:
        return not nxt.isupper()
    if low in {"c.", "f."} and re.search(r"\d\s*(?:\xb0|degrees?\s+)\s*$", s[:dot - 1], re.I):
        return False
    if len(token) == 2 and token[0].isupper():  # single-letter initial
        return nxt.isupper()
    if "." in token[:-1]:  # dotted abbreviation such as U.S.A. or Ph.D.
        return not nxt.isupper()
    return False


def split_sentences(text: str) -> list[str]:
    """Split English text into sentences, preserving punctuation and quotes."""
    ready, tail = split_ready(" ".join(text.split()))
    piece = tail.strip()
    if piece and any(ch.isalnum() for ch in piece):
        ready.append(piece)
    return ready


def split_ready(s: str) -> tuple[list[str], str]:
    """Leave uncertain punctuation and trailing whitespace in the raw tail."""

    sentences: list[str] = []
    start = 0
    i = 0
    n = len(s)

    while i < n:
        if s[i] in _ENDINGS:
            j = i + 1
            while j < n and s[j] in _ENDINGS:
                j += 1
            k = j
            while k < n and s[k] in _CLOSERS:
                k += 1

            if k == n or (s[k].isspace() and not _next_char(s, k)):
                break
            if s[k].isspace():
                if not (j == i + 1 and s[i] == "." and _is_abbrev(s, i, k)):
                    piece = " ".join(s[start:k].split())
                    if piece and any(ch.isalnum() for ch in piece):
                        sentences.append(piece)
                    start = i = k
                    continue
            i = j
            continue
        i += 1

    return sentences, s[start:]
