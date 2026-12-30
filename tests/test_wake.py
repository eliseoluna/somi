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
            stream.return_value.read_available = wake.FRAME
            stream.return_value.read.return_value = (bytes(wake.FRAME * 2), False)
            wake.listen_for_wake_word("first")
            wake.listen_for_wake_word("first")
            self.assertEqual(build.call_count, 1)
            self.assertEqual(model.reset.call_count, 2)
            self.assertEqual(stream.call_count, 2)
            wake.listen_for_wake_word("second")
            self.assertEqual(build.call_count, 2)
