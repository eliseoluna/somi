import re

_IDENTIFIER = re.compile(r"[a-z][a-z0-9_]{0,31}")


def select_facts(facts: dict, keys: list[str]) -> dict[str, str]:
    """Return validated requested facts in request order."""
    if not isinstance(facts, dict) or not isinstance(keys, list) or len(keys) > 3:
        raise ValueError("invalid input")

    selected: dict[str, str] = {}
    for key in keys:
        if (
            not isinstance(key, str)
            or _IDENTIFIER.fullmatch(key) is None
            or key in selected
            or key not in facts
        ):
            raise ValueError("invalid input")

        value = facts[key]
        if not isinstance(value, str) or not value.isprintable():
            raise ValueError("invalid input")
        trimmed = value.strip()
        if not 1 <= len(trimmed) <= 120:
            raise ValueError("invalid input")

        selected[key] = trimmed

    return selected
