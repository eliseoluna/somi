import unittest
from unittest.mock import patch

from somi import wake


class WakeTests(unittest.TestCase):
    def test_reuses_model_but_resets_state_and_reopens_stream(self):
        wake._get_model.cache_clear()
        self.addCleanup(wake._get_model.cache_clear)
        with patch.object(wake, "Model") as build, patch.object(wake.sd, "RawInputStream") as stream:
            model = build.return_value
            model.models = {"hey_somi": object()}
            model.predict.return_value = {"hey_somi": 0.9}
            stream.return_value.__enter__.return_value = stream.return_value
            stream.return_value.read_available = wake.FRAME
            stream.return_value.read.return_value = (bytes(wake.FRAME * 2), False)
            wake.listen_for_wake_word("first")
            wake.listen_for_wake_word("first")
            self.assertEqual(build.call_count, 1)
            self.assertEqual(model.reset.call_count, 2)
            self.assertEqual(stream.call_count, 2)
            wake.listen_for_wake_word("second")
            self.assertEqual(build.call_count, 2)

    def test_wake_and_command_share_one_stream(self):
        import numpy as np
        from somi import main

        with (patch.object(main, "microphone") as mic,
              patch.object(wake, "_get_model") as build,
              patch("somi.capture.VoiceDetector", return_value=lambda f: float(f[0] > 0)),
              patch.object(main, "transcribe", return_value="stop") as transcribe):
            stream = mic.return_value.__enter__.return_value
            stream.read_available = 1280
            levels = iter([99, 1, 2, 3, 4, 5] + [0] * 41)
            stream.read.side_effect = lambda n: (np.full(n, next(levels), np.int16).tobytes(), False)
            build.return_value.models = {"wake": None}
            build.return_value.predict.side_effect = [{"wake": x} for x in (0, 0, .9)]
            self.assertFalse(main.run_turn(None, first=True))
            mic.assert_called_once()
            mic.return_value.__exit__.assert_called_once()
            samples = transcribe.call_args.args[0] * 32768
            np.testing.assert_array_equal(samples[:4096], np.repeat([1, 2, 3, 4, 5],
                                                                  [1280, 1280, 512, 512, 512]))
