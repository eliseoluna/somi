import unittest
from unittest.mock import patch

import numpy as np

import train_wake


class WakeTrainingTests(unittest.TestCase):
    def test_reproducible_pcm_and_labels(self):
        with patch.object(train_wake.np, "load", return_value=np.ones(40000)):
            first = list(train_wake.examples(["synthetic"], 2, 123))
            second = list(train_wake.examples(["synthetic"], 2, 123))
        self.assertEqual(sum(label for _, label in first), 2 * len(train_wake.POSITIVES))
        self.assertEqual(len(first), 2 * (1 + len(train_wake.POSITIVES + train_wake.NEGATIVES)))
        for (clip, label), (other, expected) in zip(first, second):
            self.assertEqual(label, expected)
            self.assertEqual(clip.dtype, np.int16)
            self.assertEqual(clip.shape, (32000,))
            np.testing.assert_array_equal(clip, other)

    def test_sliding_window_adds_only_negatives(self):
        clip = np.ones(32000, dtype=np.int16)
        with patch.object(train_wake, "examples", return_value=[(clip, True), (clip, False)]):
            items = list(train_wake.training_examples(["synthetic"]))
        self.assertEqual([label for _, label in items], [True, False, False])
        self.assertTrue(np.any(items[-1][0] == 0))
        self.assertTrue(np.any(items[-1][0] == 1))
