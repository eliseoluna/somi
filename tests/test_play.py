import unittest
from unittest.mock import patch

import numpy as np

from somi import capture, play


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.sd = self.enterContext(patch.object(play, "sd"))
        self.enterContext(patch.object(play.settings, "get", return_value="true"))
        self.enterContext(patch.object(play.sf, "read", return_value=(np.zeros(10), 24000)))
        self.enterContext(patch.object(play, "_device_sample_rate", return_value=24000))
        self.mic = self.enterContext(patch.object(play, "microphone"))
        self.detect = self.enterContext(patch.object(capture, "VoiceDetector")).return_value

    def test_interrupt_aborts_and_keeps_first_frames(self):
        read = self.mic.return_value.__enter__.return_value.read
        read.return_value = (np.ones(512, dtype=np.int16).tobytes(), False)
        self.detect.side_effect = [0, .8, .8, .8, .8, .8] + [0] * 41
        with self.assertRaises(play.Interrupted) as caught:
            play.play(b"", 24000)
        self.sd.get_stream.return_value.abort.assert_called_once()
        self.sd.stop.assert_called_once()
        self.assertEqual(caught.exception.audio.size, 47 * 512)

    def test_finished_output_closes_normally(self):
        self.sd.get_stream.return_value.active = False
        play.play(b"", 24000)
        self.sd.stop.assert_called_once()
        self.sd.get_stream.return_value.abort.assert_not_called()

    def test_disabled_does_not_open_microphone(self):
        play.settings.get.return_value = "false"
        play.play(b"", 24000)
        self.mic.assert_not_called()
        self.sd.wait.assert_called_once()
