import unittest

from somi.sentences import split_sentences


class SentenceTests(unittest.TestCase):
    def test_titles_initials_and_decimals(self):
        self.assertEqual(
            split_sentences("Dr. J. Smith measured 3.14 cm. Is that right?"),
            ["Dr. J. Smith measured 3.14 cm.", "Is that right?"],
        )

    def test_quotes_and_unpunctuated_tail(self):
        self.assertEqual(
            split_sentences('She said "Really?!" Wait...  One more thing'),
            ['She said "Really?!"', "Wait...", "One more thing"],
        )

    def test_time_abbreviations(self):
        self.assertEqual(
            split_sentences("At 8 a.m. tomorrow. See you at 5 p.m. Bye!"),
            ["At 8 a.m. tomorrow.", "See you at 5 p.m.", "Bye!"],
        )

    def test_empty_and_punctuation(self):
        for text in ("", "  ", "... ?!"):
            self.assertEqual(split_sentences(text), [])
