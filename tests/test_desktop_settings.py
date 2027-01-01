import importlib.util
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
import unittest
from unittest.mock import patch


@unittest.skipUnless(importlib.util.find_spec("PySide6"), "desktop extra required")
class DesktopSettingsTests(unittest.TestCase):
    def setUp(self):
        from somi.desktop_settings import DesktopSettings

        folder = self.enterContext(TemporaryDirectory())
        self.path = Path(folder) / "config.toml"
        self.enterContext(patch.dict(os.environ, {"SOMI_CONFIG": str(self.path)}, clear=True))
        self.settings = DesktopSettings()

    def test_changes_preserve_comments_unknown_keys_and_credentials(self):
        original = '# config\r\n[llm]\r\napi_key = "synthetic"\r\n[personality]\r\ntone = "warm" # note\r\n'
        self.path.write_bytes(original.encode())
        self.settings.reload()
        self.assertNotIn("llm.api_key", self.settings.values)
        self.settings.edit("llm.api_key", "unexpected")
        self.settings.edit("personality.tone", "direct")
        self.settings.save()
        self.assertEqual(self.path.read_bytes(), original.replace('"warm"', '"direct"').encode())
        self.assertFalse(self.settings.dirty)

    def test_environment_override_remains_read_only(self):
        with patch.dict(os.environ, {"SOMI_HISTORY_RETENTION_DAYS": "7"}):
            self.settings.reload()
        self.assertTrue(self.settings.overrides["history.retention_days"])
        self.assertEqual(self.settings.values["history.retention_days"], "7")
        self.settings.edit("history.retention_days", "10")
        self.assertFalse(self.settings.dirty)

    def test_invalid_edit_keeps_every_change_pending(self):
        self.settings.edit("history.retention_days", "366")
        self.settings.edit("audio.follow_up_sec", "2.5")
        self.settings.save()
        self.assertIn("Keep conversation history", self.settings.message)
        self.assertFalse(self.path.exists())
        self.assertTrue(self.settings.dirty)
        self.settings.edit("history.retention_days", "7")
        self.settings.save()
        data = tomllib.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data, {"audio": {"follow_up_sec": 2.5}, "history": {"retention_days": 7}})

    def test_external_edit_is_preserved_until_reload(self):
        self.settings.edit("stt.language", "auto")
        self.path.write_text('[stt]\nlanguage = "ja"\n', encoding="utf-8")
        self.settings.save()
        self.assertIn("changed on disk", self.settings.message)
        self.assertTrue(self.settings.dirty)
        self.settings.reload()
        self.assertEqual(self.settings.values["stt.language"], "ja")
        self.assertFalse(self.settings.dirty)

    def test_malformed_config_cannot_be_overwritten(self):
        original = b"[audio\n"
        self.path.write_bytes(original)
        self.settings.reload()
        self.assertFalse(self.settings.editable)
        self.settings.edit("audio.input_device", "")
        self.settings.save()
        self.assertEqual(self.path.read_bytes(), original)
