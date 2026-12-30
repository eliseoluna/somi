import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

import numpy as np

import record_wake as recorder
import personalize_wake as training


class PersonalTests(unittest.TestCase):
    def test_recording_round_trip(self):
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            root = Path(tmp)
            path = recorder.clip_path(root, 0)
            samples = np.arange(64000, dtype=np.int16)
            recorder.save_clip(path, samples)
            np.testing.assert_array_equal(training.load_clip(root, 0) * 32768, samples)
            recorder.save_clip(path, -samples)
            np.testing.assert_array_equal(training.load_clip(root, 0) * 32768, -samples)

    def test_training_never_loads_holdout_or_mixes_spoken_background(self):
        root = Path("synthetic")
        with patch.object(training, "load_clip", return_value=np.ones(64000)) as load, patch.object(
            training, "voice_bounds", return_value=(512, 16000)
        ):
            clips, background = training.training_clips(root)
        self.assertEqual([args.args[1] for args in load.call_args_list], list(range(len(recorder.TRAIN))))
        self.assertIsNone(background)
        self.assertEqual(len(clips), len(recorder.TRAIN) - 1)
        self.assertEqual(recorder.clip_path(root, len(recorder.TRAIN)).parent, root / "test")

    def test_unusable_speech_rejected(self):
        with patch.object(training, "load_clip", return_value=np.zeros(64000, dtype=np.float32)), self.assertRaises(ValueError):
            training.training_clips(Path("synthetic"))

    def test_personal_labels_and_shape(self):
        recordings = [(kind, np.ones(16000)) for kind in ("wake", "negative", "question")]
        examples = list(training.personal_examples(recordings, np.zeros(64000), repeats=2))
        self.assertEqual([label for _, label in examples], [True, True, False, False, True, True])
        for clip, label in examples:
            self.assertEqual(clip.shape, (32000,))
            self.assertEqual(clip.dtype, np.int16)
