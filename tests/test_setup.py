import os
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import setup_models
from somi import launch


class SetupTests(unittest.TestCase):
    def test_new_config_and_repeat_install(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            config = Path(tmp) / "test.toml"
            setup_models.create_config(config, True)
            llm = tomllib.loads(config.read_text(encoding="utf-8"))["llm"]
            self.assertEqual(llm["model"], "deepseek-flash")
            self.assertEqual(llm["api_key"], "")
            config.write_text("# custom")
            setup_models.create_config(config, True)
            self.assertEqual(config.read_text(), "# custom")

    def test_bad_download_never_replaces_model(self):
        def download(command, check):
            Path(command[command.index("-o") + 1]).write_bytes(b"broken")

        with tempfile.TemporaryDirectory(dir=".") as tmp, patch.object(
            setup_models.subprocess, "run", side_effect=download
        ):
            with self.assertRaises(RuntimeError):
                setup_models.install_files(Path(tmp), "https://example.invalid", {"model": "bad"})
            self.assertFalse((Path(tmp) / "model").exists())

    @patch.dict(os.environ, {"DEEPSEEK_API_KEY": "test", "SOMI_LLM_API_KEY": ""})
    def test_deepseek_key_scoped_to_provider(self):
        config = {"backend": "api", "api_key": "", "base_url": "https://example.invalid"}
        with patch.object(launch.settings, "get", side_effect=lambda _, key: config[key]), patch.object(
            launch, "getpass", return_value="other"
        ) as prompt:
            launch.configure_key()
            self.assertEqual(os.environ["SOMI_LLM_API_KEY"], "other")
            config["base_url"] = "https://api.deepseek.com"
            launch.configure_key()
            self.assertEqual(os.environ["SOMI_LLM_API_KEY"], "test")
            prompt.assert_called_once()
