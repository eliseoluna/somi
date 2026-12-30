import unittest

from check_wake import Events, bursts


class EvaluationTests(unittest.TestCase):
    def test_count_distinct_threshold_crossings(self):
        for scores, expected in [
            ([.1, .2, .4], 0),
            ([.1, .5, .6, .4, .49, .5, .1, .2, .3, 0], 1),
            ([.2, .5, .5, .1, .2, 0, .7, .4, .4, .51, .49, .49, .49, .6, .9, .8], 3),
            ([0, .49, .5, .9, .49, 0, .5, .3, .3, .3, .5], 2),
        ]:
            with self.subTest(scores=scores):
                events = Events()
                for index, score in enumerate(scores):
                    events.feed(score, index)
                self.assertEqual(len(events.frames), expected)
                self.assertEqual(events.peak, max(scores))

    def test_separate_speech_with_short_pauses(self):
        self.assertEqual(bursts([.8, .3, .9] + [0] * 10 + [.8, .9]), [(0, 2), (13, 14)])
        self.assertEqual(bursts([.1, .7, .2]), [])
