import unittest

from somi.money import expand_prices


class ExpandPricesTests(unittest.TestCase):
    def test_scaled_amounts(self):
        self.assertEqual(expand_prices("$1.5 million"), "1.5 million dollars")
        self.assertEqual(expand_prices("$3 billion"), "3 billion dollars")
        self.assertEqual(expand_prices("$2 thousand"), "2 thousand dollars")

    def test_scaled_case_trillion_and_fraction(self):
        self.assertEqual(expand_prices("$1.5 MILLION"), "1.5 million dollars")
        self.assertEqual(
            expand_prices("$0.123456789 tRiLLiOn"),
            "0.123456789 trillion dollars",
        )
        self.assertEqual(
            expand_prices("$4 BILLION and $7 Thousand"),
            "4 billion dollars and 7 thousand dollars",
        )

    def test_ordinary_amounts(self):
        self.assertEqual(expand_prices("$1.01"), "1 dollar and 1 cent")
        self.assertEqual(expand_prices("$0.50"), "50 cents")
        self.assertEqual(
            expand_prices("$1,250.99"),
            "1,250 dollars and 99 cents",
        )

    def test_singular_plural_and_zero(self):
        self.assertEqual(expand_prices("$1"), "1 dollar")
        self.assertEqual(expand_prices("$2"), "2 dollars")
        self.assertEqual(expand_prices("$0.01"), "1 cent")
        self.assertEqual(expand_prices("$2.01"), "2 dollars and 1 cent")
        self.assertEqual(expand_prices("$1.5"), "1 dollar and 50 cents")
        self.assertEqual(expand_prices("$1.00"), "1 dollar")

    def test_punctuation_preserved(self):
        self.assertEqual(
            expand_prices("Cost: ($1.01), not $1.5 million!"),
            "Cost: (1 dollar and 1 cent), not 1.5 million dollars!",
        )
        self.assertEqual(
            expand_prices("A $0.50 fee; $1,250.99 total."),
            "A 50 cents fee; 1,250 dollars and 99 cents total.",
        )
        self.assertEqual(expand_prices("'$2 thousand'"), "'2 thousand dollars'")

    def test_no_partial_matches(self):
        self.assertEqual(expand_prices("$1.5 millionaire"), "$1.5 millionaire")
        self.assertEqual(expand_prices("$1.5 millions"), "$1.5 millions")
        self.assertEqual(expand_prices("US$1.01"), "US$1.01")
        self.assertEqual(expand_prices("$$1.01"), "$$1.01")
        self.assertEqual(expand_prices("$1.234"), "$1.234")
        self.assertEqual(expand_prices("$1.01abc"), "$1.01abc")

    def test_no_prices_unchanged(self):
        self.assertEqual(
            expand_prices("There is no price here."),
            "There is no price here.",
        )
        self.assertEqual(
            expand_prices("1.5 million dollars is already words."),
            "1.5 million dollars is already words.",
        )


if __name__ == "__main__":
    unittest.main()
