import unittest
from unittest.mock import patch

import numpy as np

from somi import capture


class CaptureTests(unittest.TestCase):
    def record(self, levels, **options):
        with (
            patch.object(capture, "VoiceDetector", return_value=lambda x: float(x[0] > 0)),
            patch.object(capture.sd, "RawInputStream") as stream,
        ):
            stream.return_value.__enter__.return_value.read_available = capture.FRAME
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
            [0, 3000, 3000, 3000, 0, 3000, 0, 0], start_timeout_sec=.064, silence_sec=.064
        )
        self.assertEqual(reads, 8)
        self.assertEqual(audio.size, 8 * capture.FRAME)

    def test_continuous_speech_is_capped(self):
        _, audio = self.record([3000] * 4, max_sec=.1)
        self.assertEqual(audio.size, 1600)

    def test_isolated_burst_does_not_start_capture(self):
        _, audio = self.record([0, 3000, 3000, 0], start_timeout_sec=.128)
        self.assertFalse(audio.size)

    def test_bounded_preroll(self):
        _, audio = self.record([0] * 50 + [3000] * 3 + [0], silence_sec=.032)
        self.assertEqual(audio.size, 11 * capture.FRAME)

    def test_bundled_model_rejects_loud_noise(self):
        detector = capture.VoiceDetector()
        rng = np.random.default_rng(42)
        for _ in range(20):
            frame = rng.normal(0, .12, capture.FRAME).astype(np.float32)
            self.assertLess(detector(frame), .5)

    def test_wake_buffer_cannot_trigger_transcription(self):
        _, audio = self.record([0] * 125, preroll=np.ones(2560, np.int16) * 3000)
        self.assertFalse(audio.size)

    def test_partial_wake_frame_preserves_newest_samples(self):
        for length, full, remainder in [(0, 0, 0), (100, 0, 100), (700, 1, 188), (1280, 2, 256)]:
            tail = np.arange(length, dtype=np.int16)
            _, audio = self.record([1000] * 3 + [0], preroll=tail, silence_sec=.032)
            self.assertEqual(audio.size, (full + 4) * capture.FRAME)
            np.testing.assert_array_equal(audio[:full * capture.FRAME] * 32768, tail[remainder:])
