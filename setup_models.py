"""Provision Somi's local speech models. Run after uv sync."""

import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

import openwakeword

from somi import settings
from somi.config_upgrade import upgrade

ROOT = Path(__file__).resolve().parent
WAKE_URL = "https://github.com/dscripka/openWakeWord/releases/download/v0.5.1"
VOICE_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0"
WAKE_FILES = {
    "embedding_model.onnx": "70d164290c1d095d1d4ee149bc5e00543250a7316b59f31d056cff7bd3075c1f",
    "melspectrogram.onnx": "ba2b0e0f8b7b875369a2c89cb13360ff53bac436f2895cced9f479fa65eb176f",
}
VOICE_FILES = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def install_files(directory, base_url, files):
    directory.mkdir(parents=True, exist_ok=True)
    for name, expected in files.items():
        target = directory / name
        if target.exists():
            if digest(target) != expected:
                raise RuntimeError(f"Unexpected content in {target}. Move it aside and rerun setup.")
            continue
        print(f"Downloading {name}...", flush=True)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            part = Path(tmp) / name
            subprocess.run(["curl", "-fLsS", "--retry", "3", "-o", str(part),
                            f"{base_url}/{name}"], check=True)
            if digest(part) != expected:
                raise RuntimeError(f"Checksum failed for {name}")
            part.replace(target)


def create_config(path, deepseek):
    template = (ROOT / "config.example.toml").read_text(encoding="utf-8")
    if path.exists():
        # Use the runtime defaults for missing keys, even on Windows.
        # Only a brand new Windows installation selects DeepSeek.
        backup = upgrade(path, template)
        if backup:
            print(f"Added missing settings to {path}. Backup saved at {backup}")
        else:
            print(f"Configuration already up to date at {path}")
        return backup
    if deepseek:
        # Replace just the provider section. Preserve later sections and comments.
        head, _, rest = template.partition("[llm]\n")
        _, marker, tail = rest.partition("\n[")
        if not marker:
            raise ValueError("Expected an [llm] section followed by another section")
        template = head + """[llm]
backend = "api"
base_url = "https://api.deepseek.com"
model = "deepseek-flash"
# Use Windows Credential Manager or SOMI_LLM_API_KEY for credentials.
""" + marker + tail
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(template)


def provision(home, config, deepseek):
    wake = home / "wake"
    wake.mkdir(parents=True, exist_ok=True)
    for name in ("hey_somi.onnx", "hey_somi.onnx.data"):
        if not (wake / name).exists():
            shutil.copyfile(ROOT / "assets/wake" / name, wake / name)
    install_files(home / "kokoro", VOICE_URL, VOICE_FILES)
    create_config(config, deepseek)
    return wake


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--deepseek", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--wake-only", action="store_true")
    mode.add_argument("--config-only", action="store_true", help="Update configuration without downloading models")
    args = parser.parse_args()
    if args.config_only:
        create_config(settings.config_path(), args.deepseek)
        return
    install_files(Path(openwakeword.__file__).parent / "resources/models", WAKE_URL, WAKE_FILES)
    if args.wake_only:
        return
    wake = provision(settings.config_dir(), settings.config_path(), args.deepseek)
    from somi.stt import load_model
    from somi.wake import _get_model
    print("Checking wake detector and Whisper small...", flush=True)
    _get_model(str(wake / "hey_somi.onnx"))
    load_model()
    print(f"Configuration: {settings.config_path()}")


if __name__ == "__main__":
    main()
