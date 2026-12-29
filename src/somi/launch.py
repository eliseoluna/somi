"""Prompt for a session key when launching Somi interactively."""

from getpass import getpass
import os

from somi import settings


def configure_key() -> None:
    if settings.get("llm", "backend") != "api" or settings.get("llm", "api_key").strip():
        return
    endpoint = settings.get("llm", "base_url").rstrip("/")
    key = ""
    if endpoint == "https://api.deepseek.com":
        key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not key:
        key = getpass(f"API key for {endpoint} (hidden, session only): ").strip()
    if not key:
        raise SystemExit("No API key entered.")
    os.environ["SOMI_LLM_API_KEY"] = key


if __name__ == "__main__":
    configure_key()
    from somi.main import main

    main()
