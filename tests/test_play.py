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
        self.mic.return_value.__enter__.return_value.read_available = 512
        self.detect = self.enterContext(patch.object(capture, "VoiceDetector")).return_value

    def test_interrupt_aborts_and_keeps_first_frames(self):
        read = self.mic.return_value.__enter__.return_value.read
        read.return_value = (np.ones(512, dtype=np.int16).tobytes(), False)
        self.detect.side_effect = [0, .8, .8, .8, .8, .8] + [0] * 41
        with self.assertRaises(play.Interrupted) as caught:
            with play.monitor_response() as listen:
                play.play(b"", 24000, listen)
        self.sd.get_stream.return_value.abort.assert_called_once()
        self.sd.stop.assert_called_once()
        self.assertEqual(caught.exception.audio.size, 47 * 512)

    def test_finished_output_closes_normally(self):
        self.sd.get_stream.return_value.active = False
        with play.monitor_response() as listen:
            play.play(b"", 24000, listen)
        self.sd.stop.assert_called_once()
        self.sd.get_stream.return_value.abort.assert_not_called()

    def test_disabled_does_not_open_microphone(self):
        play.settings.get.return_value = "false"
        with play.monitor_response() as listen:
            play.play(b"", 24000, listen)
        self.mic.assert_not_called()
        self.sd.wait.assert_called_once()

    def test_detector_spans_sentence_boundary(self):
        read = self.mic.return_value.__enter__.return_value.read
        read.return_value = (np.ones(512, dtype=np.int16).tobytes(), False)
        self.detect.side_effect = [.9] * 5 + [0] * 41
        self.sd.get_stream.return_value.active = False
        with self.assertRaises(play.Interrupted), play.monitor_response() as listen:
            for _ in range(3):
                listen()
            play.play(b"", 24000, listen)
            listen()
            listen()
        self.mic.assert_called_once()

    def test_input_failure_aborts_playback_and_closes_microphone(self):
        self.mic.return_value.__enter__.return_value.read.side_effect = capture.sd.PortAudioError()
        with self.assertRaises(capture.sd.PortAudioError), play.monitor_response() as listen:
            play.play(b"", 24000, listen)
        self.sd.get_stream.return_value.abort.assert_called_once()
        self.sd.stop.assert_called_once()
        self.mic.return_value.__exit__.assert_called_once()
