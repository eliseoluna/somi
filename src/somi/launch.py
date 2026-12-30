"""Interactive startup and Windows key management."""

import argparse
from getpass import getpass
import os
import sqlite3
import sys
import tomllib

from somi import credentials, dev, settings
from somi.archive import Archive
from somi.facts import select_facts
from somi.preferences import style_prompt
from somi.tools.weather import Weather

WINDOWS = sys.platform == "win32"


def prompt(endpoint: str, persist: bool) -> str:
    mode = "save in Windows Credential Manager" if persist else "session only"
    key = getpass(f"API key for {endpoint} (hidden, {mode}): ").strip()
    if not key:
        raise SystemExit("No API key entered. Nothing changed.")
    if persist:
        credentials.save(key)
        print("Saved your DeepSeek key in Windows Credential Manager.")
    return key


def configure_key() -> None:
    if settings.get("llm", "backend") != "api" or settings.get("llm", "api_key").strip():
        return
    endpoint = settings.get("llm", "base_url").rstrip("/")
    deepseek = endpoint == credentials.DEEPSEEK
    persist = WINDOWS and deepseek
    key = os.getenv("DEEPSEEK_API_KEY", "").strip() if deepseek else ""
    if persist and not key:
        key = credentials.read()
    if not key:
        key = prompt(endpoint, persist)
    # Bind the session key to this URL even if the user edits config while running.
    os.environ["SOMI_LLM_BASE_URL"] = endpoint
    os.environ["SOMI_LLM_API_KEY"] = key


def load_facts(keys: list[str]) -> dict[str, str]:
    if not keys:
        return {}
    try:
        with (settings.config_dir() / "facts.toml").open("rb") as file:
            return select_facts(tomllib.load(file), keys)
    except (OSError, ValueError):
        raise SystemExit("Check facts.toml and select up to three distinct, valid facts.") from None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true",
                        help="Show transcripts, routes, timings and replies in this terminal for this run")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--calendar", choices=("connect", "status", "disconnect"),
                       help="Manage read-only Google Calendar access on Windows and exit")
    group.add_argument("--set-key", action="store_true", help="Save or replace the DeepSeek key")
    group.add_argument("--forget-key", action="store_true", help="Delete Somi's saved DeepSeek key")
    group.add_argument("--clear-history", action="store_true", help="Delete saved conversations and exit")
    group.add_argument("--recall-history", action="store_true",
                       help="Include up to five saved exchanges in requests to the configured provider")
    parser.add_argument("--fact", action="append", default=[], metavar="KEY",
                        help="Share a facts.toml entry with the provider this session (up to three)")
    args = parser.parse_args()
    if args.fact and (args.set_key or args.forget_key or args.clear_history or args.calendar):
        parser.error("--fact can only be used when starting a conversation.")
    try:
        if args.calendar:
            if not WINDOWS:
                parser.error("Google Calendar requires Windows Credential Manager.")
            from somi.calendar.google import command
            print(command(args.calendar, settings.config_dir() / "google-calendar.json"))
            return
        if args.set_key or args.forget_key:
            if not WINDOWS:
                parser.error("Key storage requires Windows.")
            if args.set_key:
                prompt(credentials.DEEPSEEK, True)
            else:
                credentials.forget()
                print("Somi has no saved DeepSeek key.")
            return
        path = settings.config_dir() / "history.sqlite3"
        if args.clear_history:
            try:
                Archive(path, 0).clear()
            except (sqlite3.Error, OSError):
                raise SystemExit("Could not clear saved history.") from None
            print("Saved conversation history cleared.")
            return
        try:
            archive = Archive(path, int(settings.get("history", "retention_days")))
        except ValueError:
            parser.error("history.retention_days must be an integer from 0 to 365.")
        if args.recall_history and not archive.days:
            parser.error("Enable history.retention_days before recalling saved history.")
        try:
            style = style_prompt(*(settings.get("personality", key)
                                   for key in ("tone", "length", "units")))
        except ValueError as exc:
            parser.error(str(exc))
        facts = load_facts(args.fact)
        try:
            weather = Weather.configured()
        except ValueError:
            parser.error("Check weather.enabled, city, region, country and cache_minutes (1 to 60).")
        configure_key()
    except credentials.StorageError as exc:
        raise SystemExit(f"Windows credential operation failed ({exc.args[0]}).") from None
    from somi.llm import history_session
    from somi.main import main as listen

    with dev.session(args.dev), history_session(archive, args.recall_history, style=style, facts=facts, weather=weather):
        dev.show("Weather", "disabled" if not weather else
                 "enabled, home configured" if weather.home else "enabled, no home configured")
        listen()


if __name__ == "__main__":
    main()
