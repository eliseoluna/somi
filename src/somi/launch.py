"""Interactive startup and Windows key management."""

import argparse
from getpass import getpass
import json
import os
import sqlite3
import sys
import tomllib
from time import sleep

from somi import credentials, dev, settings
from somi.archive import Archive
from somi.facts import select_facts
from somi.lifecycle import COMMANDS, Lifecycle
from somi.preferences import style_prompt
from somi.tools.web_search import TARGET as WEB_SEARCH_TARGET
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


def configure_key(*, interactive=True) -> None:
    if settings.get("llm", "backend") != "api" or settings.get("llm", "api_key").strip():
        return
    endpoint = settings.get("llm", "base_url").rstrip("/")
    deepseek = endpoint == credentials.DEEPSEEK
    persist = WINDOWS and deepseek
    key = os.getenv("DEEPSEEK_API_KEY", "").strip() if deepseek else ""
    if persist and not key:
        key = credentials.read()
    if not key:
        if not interactive:
            raise SystemExit("Start Somi from the terminal to configure the API key.")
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


def watch_core(request, connection_errors):
    state = None
    connected = None
    try:
        while True:
            try:
                if state is None:
                    reply = request({"op": "status"}, timeout=.25)
                    states = [reply["state"]]
                else:
                    reply = request({"op": "events", "instance": state["instance"],
                                     "after": state["revision"]}, timeout=.25)
                    states = [reply["state"]] if reply["reset"] else reply["events"]
                for event in states:
                    print(json.dumps({"connected": True, "state": event}), flush=True)
                state = reply["state"]
                connected = True
            except connection_errors:
                if connected is not False:
                    print(json.dumps({"connected": False}), flush=True)
                state = None
                connected = False
            sleep(.25)
    except KeyboardInterrupt:
        return


def start_windows(args, parser, path):
    from pywintypes import error
    from somi.windows_ipc import InstanceActive, PipeServer, request

    connection_errors = (OSError, error, ValueError)
    if args.core == "watch":
        watch_core(request, connection_errors)
        return
    try:
        if args.core:
            print(json.dumps(request({"op": args.core})))
            return
        control = Lifecycle()
        try:
            server = PipeServer(control.request)
        except InstanceActive:
            state = request({"op": "activate"})["state"]
            if state["phase"] == "stopping":
                raise SystemExit("Somi is stopping. Try launching it again after it exits.")
            print("Somi is already running.")
            if args.dev or args.recall_history or args.fact:
                print("Restart Somi to apply launch options.")
            return
    except connection_errors:
        raise SystemExit("Could not connect to the local Somi core.") from None
    with server:
        run_core(args, parser, path, control=control)


def run_core(args, parser, path, *, control=None):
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
    if args.background_core:
        configure_key(interactive=False)
    else:
        configure_key()
    if control and control.stopping:
        return

    from somi.llm import history_session
    from somi.main import main as listen

    publish_turn = control.record_conversation if control else None
    with dev.session(args.dev), history_session(archive, args.recall_history, style=style, facts=facts,
                                               weather=weather, publish_turn=publish_turn):
        dev.show("Weather", "disabled" if not weather else
                 "enabled, home configured" if weather.home else "enabled, no home configured")
        if control:
            listen(control=control)
        else:
            listen()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dev", action="store_true",
                        help="Show transcripts, routes, timings and replies in this terminal for this run")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--calendar", choices=("connect", "status", "disconnect"),
                       help="Manage read-only Google Calendar access on Windows and exit")
    group.add_argument("--core", choices=COMMANDS,
                       help="Send a local command to the running Windows core")
    group.add_argument("--tray", action="store_true", help="Open the Windows desktop and system tray")
    group.add_argument("--background-core", action="store_true", help=argparse.SUPPRESS)
    group.add_argument("--set-key", action="store_true", help="Save or replace the DeepSeek key")
    group.add_argument("--forget-key", action="store_true", help="Delete Somi's saved DeepSeek key")
    group.add_argument("--set-search-key", action="store_true", help="Save a Brave Answers key")
    group.add_argument("--forget-search-key", action="store_true", help="Delete the saved Brave Answers key")
    group.add_argument("--clear-history", action="store_true", help="Delete saved conversations and exit")
    group.add_argument("--recall-history", action="store_true",
                       help="Include up to five saved exchanges in requests to the configured provider")
    parser.add_argument("--fact", action="append", default=[], metavar="KEY",
                        help="Share a facts.toml entry with the provider this session (up to three)")
    args = parser.parse_args()
    if args.fact and (args.set_key or args.forget_key or args.set_search_key or args.forget_search_key
                      or args.clear_history or args.calendar
                      or args.core or args.tray or args.background_core):
        parser.error("--fact can only be used when starting a conversation.")
    if args.tray:
        if not WINDOWS:
            parser.error("--tray requires Windows.")
        if args.dev:
            parser.error("--dev applies to terminal core launches.")
        try:
            from somi.tray import run_tray
        except ModuleNotFoundError as exc:
            if exc.name != "PySide6":
                raise
            raise SystemExit("Run setup.cmd to install the Windows tray dependencies.") from None
        raise SystemExit(run_tray())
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
        if args.set_search_key or args.forget_search_key:
            if not WINDOWS:
                parser.error("On Linux, supply the Brave Answers key with SOMI_WEB_SEARCH_API_KEY.")
            if args.set_search_key:
                key = getpass("Brave Answers API key (hidden, Windows Credential Manager): ").strip()
                if not key:
                    raise SystemExit("No API key entered. Nothing changed.")
                credentials.save(key, target=WEB_SEARCH_TARGET)
                print("Saved the Brave Answers key.")
            else:
                credentials.forget(target=WEB_SEARCH_TARGET)
                print("Somi has no saved Brave Answers key.")
            return
        path = settings.config_dir() / "history.sqlite3"
        if args.clear_history:
            try:
                Archive(path, 0).clear()
            except (sqlite3.Error, OSError):
                raise SystemExit("Could not clear saved history.") from None
            print("Saved conversation history cleared.")
            return
        if WINDOWS:
            start_windows(args, parser, path)
        elif args.core:
            parser.error("--core requires Windows.")
        else:
            run_core(args, parser, path)
    except credentials.StorageError as exc:
        raise SystemExit(f"Windows credential operation failed ({exc.args[0]}).") from None


if __name__ == "__main__":
    main()
