"""Interactive startup and Windows key management."""

import argparse
from getpass import getpass
import os
import sys

from somi import credentials, settings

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


def main() -> None:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--set-key", action="store_true", help="Save or replace the DeepSeek key")
    group.add_argument("--forget-key", action="store_true", help="Delete Somi's saved DeepSeek key")
    args = parser.parse_args()
    try:
        if args.set_key or args.forget_key:
            if not WINDOWS:
                parser.error("Key storage requires Windows.")
            if args.set_key:
                prompt(credentials.DEEPSEEK, True)
            else:
                credentials.forget()
                print("Somi has no saved DeepSeek key.")
            return
        configure_key()
    except credentials.StorageError as exc:
        raise SystemExit(f"Windows credential operation failed ({exc.args[0]}).") from None
    from somi.main import main as listen

    listen()


if __name__ == "__main__":
    main()
