import tomllib
import unittest
from pathlib import Path
import tempfile
from unittest.mock import patch

from somi.config_upgrade import upgrade
from somi.config_upgrade import merge_missing

ORIGINAL = """[display]
# existing brightness
brightness = 80
custom = "keep"
[theme]
name = "dark"
"""

TEMPLATE = """[display]
# replace brightness
brightness = 50
# set contrast
contrast = 120
[theme]
name = "light"
# set accent
accent = "blue"
[audio]
# set volume
volume = 70
"""

class TestMergeMissing(unittest.TestCase):
    def test_preserves_existing_and_adds_missing(self):
        merged = merge_missing(ORIGINAL, TEMPLATE)
        data = tomllib.loads(merged)
        self.assertEqual(data["display"], {"brightness": 80, "contrast": 120, "custom": "keep"})
        self.assertEqual(data["theme"], {"name": "dark", "accent": "blue"})
        self.assertEqual(data["audio"], {"volume": 70})
        for comment in ("# existing brightness", "# set contrast", "# set accent", "# set volume"):
            self.assertIn(comment, merged)
        self.assertRegex(merged, r"# set contrast\s*\ncontrast\s*=\s*120")
        self.assertNotIn("# replace brightness", merged)

    def test_second_run_is_stable(self):
        merged = merge_missing(ORIGINAL, TEMPLATE)
        self.assertEqual(merge_missing(merged, TEMPLATE), merged)


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(tempfile.TemporaryDirectory())) / "config.toml"
        self.original = b'[display]\r\nbrightness = 0 # custom\r\n'
        self.path.write_bytes(self.original)

    def test_exact_backup_and_repeat(self):
        backup = upgrade(self.path, TEMPLATE)
        self.assertEqual(backup.read_bytes(), self.original)
        updated = self.path.read_bytes()
        self.assertIn(b"brightness = 0 # custom\r\n", updated)
        self.assertNotIn(b"\n", updated.replace(b"\r\n", b""))
        self.assertIsNone(upgrade(self.path, TEMPLATE))
        # Windows runners can expose TEMP via an 8.3 alias such as RUNNER~1.
        only_backup, = self.path.parent.glob("*.bak")
        self.assertTrue(only_backup.samefile(backup))

    def test_malformed_config_untouched(self):
        self.path.write_bytes(b"[broken")
        with self.assertRaises(ValueError):
            upgrade(self.path, TEMPLATE)
        self.assertEqual(self.path.read_bytes(), b"[broken")
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_failed_replace_preserves_original_and_backup(self):
        with patch.object(Path, "replace", side_effect=PermissionError), self.assertRaises(PermissionError):
            upgrade(self.path, TEMPLATE)
        self.assertEqual(self.path.read_bytes(), self.original)
        backup, = self.path.parent.glob("*.bak")
        self.assertEqual(backup.read_bytes(), self.original)
