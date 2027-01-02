"""The editable desktop subset of Somi's TOML configuration."""

import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
import tomllib

from PySide6.QtCore import QObject, Property, Signal, Slot
import tomlkit

from somi import settings


def field(key, label, kind="text", *, options=(), minimum=0, maximum=0, help_text=""):
    return {"id": key, "label": label, "kind": kind, "options": list(options),
            "min": minimum, "max": maximum, "help": help_text}


SECTIONS = [
    {"title": "Web search", "fields": [
        field("web_search.enabled", "Enable public web lookups", "bool",
              help_text="Web lookup sends the current search online."),
        field("web_search.backend", "Web search backend", "choice", options=("auto", "deepseek", "ddgs", "brave"),
              help_text="Auto prefers DeepSeek when available, then tries DuckDuckGo. DDGS works with local and API models."),
        field("web_search.browser_engine", "Browser fallback search engine", "choice",
              options=("google", "duckduckgo", "bing"),
              help_text="Opens your default browser only when you ask or click Open in browser."),
    ]},
    {"title": "Home tool pins", "fields": [
        field("desktop.left_pin", "Left pin", "choice", options=("none", "calendar", "reminders", "weather")),
        field("desktop.right_pin", "Right pin", "choice", options=("none", "calendar", "reminders", "weather")),
    ]},
    {"title": "Listening", "fields": [
        field("audio.input_device", "Microphone", help_text="Exact device name. Leave blank for the system default."),
        field("audio.interruptible", "Allow interruptions during speech", "bool",
              help_text="Use headphones to prevent Somi from hearing its own voice."),
        field("audio.follow_up_sec", "Follow-up window (seconds)",
              help_text="Use 0 to disable follow-up listening."),
        field("stt.language", "Recognition language", help_text="Use a Whisper language code or auto."),
    ]},
    {"title": "Speech", "fields": [
        field("tts.backend", "Speech backend", "choice", options=("kokoro", "remote"),
              help_text="Remote speech sends reply text to your configured speech server."),
        field("tts.voice", "Kokoro voice"),
        field("tts.lang", "Kokoro language"),
        field("tts.remote_voice", "Remote voice", help_text="Leave blank to use the configured voice."),
        field("tts.remote_language", "Remote language"),
    ]},
    {"title": "Responses", "fields": [
        field("personality.tone", "Tone", "choice", options=("neutral", "warm", "direct", "playful")),
        field("personality.length", "Reply length", "choice", options=("brief", "standard", "detailed")),
        field("personality.units", "Units", "choice", options=("default", "metric", "imperial")),
        field("tools.mode", "Tool mode", "choice", options=("auto", "local", "enabled", "off"),
              help_text="Enabled also sends tool schemas to providers other than DeepSeek."),
    ]},
    {"title": "History", "fields": [
        field("history.retention_days", "Keep conversation history (days)", "int", maximum=365,
              help_text="0 keeps history in memory. Somi stores retained exchanges as plain text locally."),
    ]},
    {"title": "Weather", "id": "weather", "fields": [
        field("weather.enabled", "Enable Open-Meteo forecasts", "bool",
              help_text="Forecast lookups send the requested place and forecast coordinates to Open-Meteo."),
        field("weather.city", "Home city", help_text="Leave blank to enter a city for each lookup."),
        field("weather.region", "Home region"),
        field("weather.country", "Home country code"),
        field("weather.cache_minutes", "Current conditions cache (minutes)", "int", minimum=1, maximum=60),
    ]},
]
FIELDS = {entry["id"]: entry for section in SECTIONS for entry in section["fields"]}


def normalize(key, value):
    kind = FIELDS[key]["kind"]
    if kind == "bool" and isinstance(value, bool):
        return value
    if kind == "int" and re.fullmatch(r"[0-9]{1,3}", str(value).strip()):
        number = int(value)
        if FIELDS[key]["min"] <= number <= FIELDS[key]["max"]:
            return number
    if kind in ("text", "choice") and isinstance(value, str):
        value = value.strip()
        if key == "audio.follow_up_sec":
            if re.fullmatch(r"[0-9]{1,8}(?:\.[0-9]{1,8})?", value):
                return float(value) if "." in value else int(value)
        elif kind == "choice":
            if value in FIELDS[key]["options"]:
                return value
        elif key in ("weather.city", "weather.region", "weather.country"):
            if (len(value) <= 64 and all(c.isalpha() or c in " .-'’" for c in value)
                    and (key != "weather.city" or not value or any(c.isalpha() for c in value))):
                return value
        elif key in ("audio.input_device", "tts.remote_voice") or value:
            return value
    raise ValueError(f"Check the value for {FIELDS[key]['label']}.")


def _read(path):
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _replace(path, original, updated):
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    staged = Path(stream.name)
    try:
        with stream:
            stream.write(updated)
        if _read(path) != original:
            raise FileExistsError
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


class DesktopSettings(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.reload()

    sections = Property("QVariantList", lambda self: SECTIONS, constant=True)
    values = Property("QVariantMap", lambda self: self._values, notify=changed)
    pins = Property("QVariantMap", lambda self: {
        side: self._saved.get(f"desktop.{side}_pin", settings.DEFAULTS["desktop"][f"{side}_pin"])
        for side in ("left", "right")
    }, notify=changed)
    overrides = Property("QVariantMap", lambda self: self._overrides, notify=changed)
    editable = Property(bool, lambda self: self._editable, notify=changed)
    dirty = Property(bool, lambda self: self._values != self._saved, notify=changed)
    message = Property(str, lambda self: self._message, notify=changed)

    @Slot()
    def reload(self):
        self._values = {}
        self._saved = {}
        self._overrides = {}
        self._message = ""
        self._editable = False
        try:
            self._path = settings.config_path().resolve()
            self._original = _read(self._path)
            data = tomllib.loads((self._original or b"").decode("utf-8"))
            for key, entry in FIELDS.items():
                section, name = key.split(".")
                value = data.get(section, {}).get(name, settings.DEFAULTS[section][name])
                override = os.getenv(f"SOMI_{section.upper()}_{name.upper()}")
                if override:
                    self._overrides[key] = True
                    value = override
                if entry["kind"] == "bool":
                    value = str(value).lower() == "true"
                else:
                    # Preserve the raw value until the user edits it.
                    value = str(value)
                self._values[key] = value
        except (OSError, ValueError, RuntimeError, AttributeError):
            self._message = "Couldn’t read settings. Check config.toml, then reload."
        else:
            self._editable = True
        self._saved = self._values.copy()
        self.changed.emit()

    @Slot(str, "QVariant")
    def edit(self, key, value):
        if self._editable and key in FIELDS and not self._overrides.get(key):
            value = bool(value) if FIELDS[key]["kind"] == "bool" else str(value)
            if self._values[key] != value:
                self._values[key] = value
                self._message = ""
                self.changed.emit()

    @Slot()
    def save(self):
        if not self._editable or not self.dirty:
            return
        try:
            changes = {key: normalize(key, value) for key, value in self._values.items()
                       if self._saved[key] != value}
        except ValueError as exc:
            self._message = str(exc)
        else:
            try:
                self._save_changes(changes)
            except FileExistsError:
                self._message = "Config.toml changed on disk. Reload before saving."
            except (OSError, ValueError, TypeError, tomlkit.exceptions.TOMLKitError):
                self._message = "Couldn’t save settings. Check config.toml and try again."
            else:
                self.reload()
                self._message = "Settings saved. Restart Somi to apply all changes."
        self.changed.emit()

    def _save_changes(self, changes):
        original = (self._original or b"").decode("utf-8")
        doc = tomlkit.parse(original)
        expected = tomllib.loads(original)
        for key, value in changes.items():
            section, name = key.split(".")
            if section not in doc:
                doc.add(section, tomlkit.table())
            doc[section][name] = value
            expected.setdefault(section, {})[name] = value
        updated = doc.as_string()
        if "\r\n" in original:
            updated = updated.replace("\r\n", "\n").replace("\n", "\r\n")
        if tomllib.loads(updated) != expected:
            raise ValueError("Unexpected configuration change.")
        _replace(self._path, self._original, updated.encode("utf-8"))
