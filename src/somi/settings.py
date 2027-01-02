"""Config loading module for Somi - TOML file with env-var override.

Precedence (highest first):
    1. env var SOMI_<SECTION>_<KEY>     (e.g SOMI_LLM_BACKEND)
    2. config.toml
    3. built-in default

The config file lives under the XDG config directory. Override its path with
SOMI_CONFIG. The file is machine-specific and stays out of git; see
config.example.toml for the documented template.
"""

import os
import tomllib
from pathlib import Path

DEFAULTS = {
    "web_search": {"enabled": False, "backend": "auto", "browser_engine": "google"},
    "desktop": {"left_pin": "calendar", "right_pin": "weather"},
    "weather": {"enabled": False, "city": "", "region": "", "country": "", "cache_minutes": 10},
    "tools": {"mode": "auto"},
    "personality": {"tone": "neutral", "length": "standard", "units": "default"},
    "history": {"retention_days": 0},
    "audio": {"input_device": "", "interruptible": True, "follow_up_sec": 5},
    "stt": {"language": "en"},
    "llm": {
        "backend": "local",                         # local | api | desktop
        "base_url": "http://127.0.0.1:8080/v1",
        "api_key": "",
        "model": "Qwen3.6-27B-Q4_K_M.gguf",
    },
    "tts": {
        "backend": "kokoro",                        # kokoro | remote
        "url": "http://127.0.0.1:8081/v1/audio/speech",
        "remote_voice": "",
        "remote_language": "English",
        "voice": "af_heart",
        "lang": "en-us",
    },
    "wake": {},
    "service": {
        "llama_server_bin": "llama-server",
        "model_path": "",
        "context": "8192",
    }
}


def config_dir() -> Path:
    """Common root for managed models, configuration and service state."""
    base = Path(os.getenv("XDG_CONFIG_HOME") or ".")
    if not base.is_absolute():
        base = Path.home() / ".config"
    return base / "somi"


def config_path() -> Path:
    env = os.getenv("SOMI_CONFIG")
    if env:
        return Path(env).expanduser()
    return config_dir() / "config.toml"


def _load_toml() -> dict:
    path = config_path()
    if not path.exists():
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


def load() -> dict:
    """Return the merged config: defaults overlaid with config.toml values."""
    data = {section: dict(values) for section, values in DEFAULTS.items()}
    home = config_dir()
    data["tts"]["kokoro_model"] = str(home / "kokoro/kokoro-v1.0.onnx")
    data["tts"]["kokoro_voices"] = str(home / "kokoro/voices-v1.0.bin")
    data["wake"]["word"] = str(home / "wake/hey_somi.onnx")
    toml = _load_toml()
    for section, values in toml.items():
        if section in data:
            data[section].update(values)
    return data


def get(section: str, key: str) -> str:
    """Resolve one setting: env var > config.toml > default."""
    env_key = f"SOMI_{section.upper()}_{key.upper()}"
    if os.getenv(env_key):
        return os.getenv(env_key)

    value = load()[section].get(key, DEFAULTS[section].get(key, ""))
    # expand ~ in paths
    if isinstance(value, str) and value.startswith("~/"):
        value = os.path.expanduser(value)
    return str(value)
