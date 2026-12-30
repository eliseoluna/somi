import os
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import setup_models
from somi import launch, settings


class SetupTests(unittest.TestCase):
    def test_new_config_and_repeat_install(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            config = Path(tmp) / "test.toml"
            setup_models.create_config(config, True)
            data = tomllib.loads(config.read_text(encoding="utf-8"))
            self.assertEqual(data["stt"]["language"], "en")
            llm = data["llm"]
            self.assertEqual(llm["model"], "deepseek-flash")
            self.assertNotIn("api_key", llm)
            config.write_text("# custom")
            setup_models.create_config(config, True)
            self.assertTrue(config.read_text(encoding="utf8").startswith("# custom"))
            self.assertEqual(tomllib.loads(config.read_text(encoding="utf8"))["llm"]["backend"], "local")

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

    def test_shared_setup_uses_managed_paths_and_keeps_custom_files(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp, patch.dict(os.environ, {
            "XDG_CONFIG_HOME": str(Path(tmp).resolve()), "SOMI_CONFIG": ""
        }), patch.object(setup_models, "install_files") as install:
            root = settings.config_dir()
            config = settings.config_path()
            wake = setup_models.provision(root, config, False)
            install.assert_called_once_with(root / "kokoro", setup_models.VOICE_URL, setup_models.VOICE_FILES)
            self.assertEqual(settings.load()["llm"]["base_url"], "http://127.0.0.1:8080/v1")
            self.assertEqual(Path(settings.load()["wake"]["word"]), wake / "hey_somi.onnx")
            self.assertTrue((wake / "hey_somi.onnx.data").is_file())
            (wake / "hey_somi.onnx").write_bytes(b"custom")
            original = config.read_bytes()
            setup_models.provision(root, config, True)
            self.assertEqual(config.read_bytes(), original)
            self.assertEqual((wake / "hey_somi.onnx").read_bytes(), b"custom")

    def test_existing_corrupt_file_is_preserved_and_reported(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp, patch.object(setup_models.subprocess, "run") as download:
            path = Path(tmp) / "model"
            path.write_bytes(b"custom")
            with self.assertRaisesRegex(RuntimeError, "Unexpected content"):
                setup_models.install_files(path.parent, "https://example.invalid", {"model": "bad"})
            self.assertEqual(path.read_bytes(), b"custom")
            download.assert_not_called()
