import unittest

from somi.pipeline import spoken_sentences


class SpeechTests(unittest.TestCase):
    def test_all_chunk_boundaries(self):
        cases = [
            ("$1.5 million", "1 point five million dollars"),
            ("$3 billion.", "3 billion dollars."),
            ("$ 2 thousand", "2 thousand dollars"),
            ("About -17.777778°C.", "About minus 17 point seven eight degrees Celsius."),
            ("0.0001°C", "0 point zero zero zero one degrees Celsius"),
            ("The answer is 44.1.", "The answer is 44 point one."),
            ("−0.05°C", "minus 0 point zero five degrees Celsius"),
            ("12.50% of .5", "12 point five zero percent of 0 point five"),
            ("5 * 3 = 15", "5 times 3 equals 15"),
            ("**2.5** × 3", "2 point five times 3"),
            ("Rock & roll 24/7.", "Rock and roll twenty four seven."),
            ("6 / 2", "6 divided by 2"),
            ("1.2 - 0.3", "1 point two minus 0 point three"),
            ("I’m sure it’s 72°F", "I'm sure it's 72 degrees Fahrenheit"),
            ("$5, or 20% off", "5 dollars, or 20 percent off"),
            ("5 - 2 = 3", "5 minus 2 equals 3"),
            ("2 + 2 = 4", "2 plus 2 equals 4"),
            ("The jacket costs $40.", "The jacket costs 40 dollars."),
            ("The battery is at 60%.", "The battery is at 60 percent."),
            ("Heat the solution to 90 degrees C.", "Heat the solution to 90 degrees Celsius."),
            ("Store the sample at 40 degrees F.", "Store the sample at 40 degrees Fahrenheit."),
            ("The equation is 2+3=5.", "The equation is 2 plus 3 equals 5."),
            ("The 2+3=5 note says the $1 drink is 25% off at 20 degrees C, while the oven is at 68 degrees F.",
             "The 2 plus 3 equals 5 note says the 1 dollar drink is 25 percent off at 20 degrees Celsius, while the oven is at 68 degrees Fahrenheit."),
            ("“$1.01 at −1°C!”", '"1 dollar and 1 cent at minus 1 degree Celsius!"'),
            ("$0.50 and $1,250.99", "50 cents and 1,250 dollars and 99 cents"),
        ]
        for text, expected in cases:
            for i in range(len(text) + 1):
                with self.subTest(text=text, split=i):
                    self.assertEqual(list(spoken_sentences([text[:i], text[i:]])), [expected])

    def test_normalization_after_splitting(self):
        self.assertEqual(list(spoken_sentences(iter("**44.1.** That's 22.222222 degrees Celsius."))),
                         ["44 point one.", "That's about 22 point two two degrees Celsius."])
        self.assertEqual(list(spoken_sentences(iter("**It’s $3.50.** Next: 25%."))),
                         ["It's 3 dollars and 50 cents.", "Next: 25 percent."])

    def test_temperature_unit_is_not_a_personal_initial(self):
        for scale in ("72\xb0F", "72 degrees F"):
            self.assertEqual(list(spoken_sentences(iter(f"It is {scale}. It costs $5."))),
                             ["It is 72 degrees Fahrenheit.", "It costs 5 dollars."])
