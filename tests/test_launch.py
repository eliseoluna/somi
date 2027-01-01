import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sounddevice as sd

from somi import credentials, devices, launch


class KeyTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"DEEPSEEK_API_KEY": "", "SOMI_LLM_API_KEY": ""}))
        self.enterContext(patch.object(launch, "WINDOWS", True))
        self.config = {"backend": "api", "base_url": credentials.DEEPSEEK, "api_key": ""}
        self.enterContext(patch.object(launch.settings, "get", side_effect=lambda _, k: self.config[k]))
        self.read = self.enterContext(patch.object(credentials, "read", return_value=""))
        self.save = self.enterContext(patch.object(credentials, "save"))
        self.prompt = self.enterContext(patch.object(launch, "getpass", return_value="dummy"))

    def test_first_launch_then_saved_key(self):
        launch.configure_key()
        self.save.assert_called_once_with("dummy")
        self.read.return_value = "saved"
        launch.configure_key()
        self.prompt.assert_called_once()
        self.assertEqual(os.environ["SOMI_LLM_API_KEY"], "saved")
        self.assertEqual(os.environ["SOMI_LLM_BASE_URL"], credentials.DEEPSEEK)

    def test_non_windows_prompt_does_not_access_windows_credentials(self):
        with patch.object(launch, "WINDOWS", False):
            launch.configure_key()
        self.prompt.assert_called_once()
        self.assertIn("session only", self.prompt.call_args.args[0])
        self.read.assert_not_called()
        self.save.assert_not_called()
        self.assertEqual(os.environ["SOMI_LLM_API_KEY"], "dummy")

    def test_other_endpoint_never_gets_windows_key(self):
        self.config["base_url"] = "https://example.invalid"
        launch.configure_key()
        self.read.assert_not_called()
        self.save.assert_not_called()

    def test_empty_prompt_preserves_existing_entry(self):
        self.prompt.return_value = " "
        with self.assertRaises(SystemExit):
            launch.prompt(credentials.DEEPSEEK, True)
        self.save.assert_not_called()

    def test_configured_key_takes_precedence(self):
        self.config["api_key"] = "configured"
        launch.configure_key()
        self.read.assert_not_called()
        self.prompt.assert_not_called()

    def test_background_core_with_no_key_exits_without_prompting(self):
        with self.assertRaisesRegex(SystemExit, "terminal"):
            launch.configure_key(interactive=False)
        self.prompt.assert_not_called()
        self.save.assert_not_called()


class MicrophoneTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(launch.settings, "get", return_value="Headset (EarPods)"))
        self.devices = self.enterContext(patch.object(sd, "query_devices"))
        self.check = self.enterContext(patch.object(sd, "check_input_settings"))
        self.default = self.enterContext(patch.object(sd, "default"))
        self.default.device = [1, 6]

    def test_prefers_input_and_leaves_output_alone(self):
        mic = dict(name="Headset (EarPods)", index=11, max_input_channels=1)
        self.devices.side_effect = [
            [dict(mic, index=6, max_input_channels=0), mic], mic
        ]
        devices.configure_input()
        self.assertEqual(self.default.device, [11, 6])
        self.check.assert_called_once_with(channels=1, samplerate=16000, dtype="int16")

    def test_no_silent_switch_to_other_microphone(self):
        self.devices.return_value = []
        with self.assertRaises(sd.PortAudioError):
            devices.configure_input()
        self.check.assert_not_called()


class EntryPointTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(launch, "WINDOWS", False))

    def test_personality_from_config_and_environment(self):
        from somi import llm

        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        config = root / "config.toml"
        config.write_text('[personality]\ntone="warm"\nlength="brief"\nunits="metric"')
        prompts = []
        with (
            patch.dict(os.environ, {"SOMI_CONFIG": str(config), "XDG_CONFIG_HOME": str(root),
                                    "SOMI_PERSONALITY_TONE": "playful"},
                       clear=True),
            patch("sys.argv", ["somi"]),
            patch.object(launch, "configure_key"),
            patch("somi.main.main", side_effect=lambda: prompts.append(llm._messages("test", True)[0]["content"])),
        ):
            launch.main()
        self.assertIn("playful", prompts[0])
        self.assertIn("one sentence", prompts[0])
        self.assertIn("metric", prompts[0])
        self.assertNotIn("playful", llm._messages("test", True)[0]["content"])

    def test_console_script_configures_credentials_before_listening(self):
        import tomllib

        project = Path(__file__).resolve().parents[1] / "pyproject.toml"
        script = tomllib.loads(project.read_text())["project"]["scripts"]["somi"]
        self.assertEqual(script, "somi.launch:main")
        events = []
        with (
            patch("sys.argv", ["somi"]),
            patch.object(launch.settings, "get", side_effect=lambda s, k: str(launch.settings.DEFAULTS[s][k])),
            patch.object(launch, "configure_key", side_effect=lambda: events.append("key")),
            patch("somi.main.main", side_effect=lambda: events.append("listen")),
        ):
            launch.main()
        self.assertEqual(events, ["key", "listen"])
