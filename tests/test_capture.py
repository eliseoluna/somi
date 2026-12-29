import unittest
from unittest.mock import patch

import numpy as np

from somi import capture


class CaptureTests(unittest.TestCase):
    def record(self, levels, **options):
        with patch.object(capture.sd, "RawInputStream") as stream:
            read = stream.return_value.__enter__.return_value.read
            read.side_effect = (
                (np.full(capture.FRAME, level, dtype=np.int16).tobytes(), False)
                for level in levels
            )
            result = capture.record_until_silence(**options)
            return read.call_count, result

    def test_false_wake(self):
        reads, audio = self.record([0] * 126)
        self.assertEqual(reads, 125)
        self.assertEqual(audio.size, 0)

    def test_speech_at_deadline_and_short_pause(self):
        reads, audio = self.record(
            [0, 3000, 0, 3000, 0, 0, 3000], start_timeout_sec=.064, silence_sec=.064
        )
        self.assertEqual(reads, 6)
        self.assertEqual(audio.size, 6 * capture.FRAME)

    def test_continuous_speech_is_capped(self):
        _, audio = self.record([3000] * 4, max_sec=.1)
        self.assertEqual(audio.size, 1600)
