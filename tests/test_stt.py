import unittest
from unittest.mock import Mock, patch

from somi import settings, stt


class TranscriptionTests(unittest.TestCase):
    def test_language_setting(self):
        self.assertEqual(settings.DEFAULTS["stt"]["language"], "en")
        model = self.enterContext(patch.object(stt, "load_model")).return_value
        model.transcribe.return_value = ([Mock(text=" hello ")], None)
        for configured, expected in (("en", "en"), (" ES ", "es"), ("Auto", None)):
            with self.subTest(language=configured), patch.object(settings, "get", return_value=configured):
                self.assertEqual(stt.transcribe("audio"), "hello")
                model.transcribe.assert_called_with("audio", beam_size=5, language=expected)
