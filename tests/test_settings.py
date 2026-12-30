import os
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from somi import settings


class SettingsTests(unittest.TestCase):
    def setUp(self):
        root = self.enterContext(tempfile.TemporaryDirectory(dir="."))
        self.home = Path(root).resolve() / "test home"
        self.enterContext(patch.object(Path, "home", return_value=self.home))
        self.enterContext(patch.dict(os.environ, {"SOMI_CONFIG": "", "XDG_CONFIG_HOME": ""}))

    def test_missing_or_relative_base_uses_home(self):
        for base in ("", "relative base"):
            os.environ["XDG_CONFIG_HOME"] = base
            self.assertEqual(settings.config_path(), self.home / ".config/somi/config.toml")

    def test_absolute_base_includes_models(self):
        os.environ["XDG_CONFIG_HOME"] = str(self.home)
        root = self.home / "somi"
        self.assertEqual(settings.config_path(), root / "config.toml")
        data = settings.load()
        self.assertEqual(Path(data["wake"]["word"]), root / "wake/hey_somi.onnx")
        self.assertEqual(Path(data["tts"]["kokoro_model"]), root / "kokoro/kokoro-v1.0.onnx")
        self.assertEqual(Path(data["tts"]["kokoro_voices"]), root / "kokoro/voices-v1.0.bin")

    def test_explicit_file_preserves_custom_paths_and_endpoints(self):
        config = self.home / "custom.toml"
        config.parent.mkdir()
        config.write_text('[wake]\nword="custom.onnx"\n[llm]\nbase_url="http://lan.invalid"')
        os.environ.update(SOMI_CONFIG=str(config), XDG_CONFIG_HOME=str(self.home / "base"))
        self.assertEqual(settings.config_path(), config)
        data = settings.load()
        self.assertEqual(data["wake"]["word"], "custom.onnx")
        self.assertEqual(data["llm"]["base_url"], "http://lan.invalid")
        self.assertEqual(Path(data["tts"]["kokoro_model"]).parent, self.home / "base/somi/kokoro")

    def test_default_and_example_servers_are_loopback(self):
        template = Path("config.example.toml").read_text(encoding="utf8")
        for cfg in (settings.load(), tomllib.loads(template)):
            self.assertEqual(cfg["llm"]["base_url"], "http://127.0.0.1:8080/v1")
            self.assertEqual(cfg["tts"]["url"], "http://127.0.0.1:8081/v1/audio/speech")
