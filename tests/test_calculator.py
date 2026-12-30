import unittest

from somi.tools.calculator import calculate


class CalculatorTest(unittest.TestCase):
    def assertInvalid(self, expression):
        with self.assertRaises(ValueError) as caught:
            calculate(expression)
        self.assertEqual(str(caught.exception), "invalid expression")

    def test_precedence_and_parentheses(self):
        cases = {
            "1+2*3": "7",
            "(1+2)*3": "9",
            "6/2*3": "9",
            "10-4-3": "3",
            "-(2+3)*4": "-20",
            "2*(3+4*(5-1))": "38",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                self.assertEqual(calculate(expression), expected)

    def test_decimals_are_exact_and_trimmed(self):
        cases = {
            "0.1+0.2": "0.3",
            "1.2500+2.750": "4",
            "5.00*2.0": "10",
            "100.00": "100",
            "1/8": "0.125",
            "10/4": "2.5",
            "0.00000000001*100000000000": "1",
            "-0.0": "0",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                self.assertEqual(calculate(expression), expected)

    def test_unary_signs_and_multiplicative_forms(self):
        cases = {
            "--5": "5",
            "+-5": "-5",
            "1--2": "3",
            "1+-2": "-1",
            "1++2": "3",
            "2*-3": "-6",
            "2/-4": "-0.5",
        }
        for expression, expected in cases.items():
            with self.subTest(expression=expression):
                self.assertEqual(calculate(expression), expected)

    def test_spaces_and_leading_decimal_point(self):
        self.assertEqual(calculate(" 2 * ( 3 + 1 ) "), "8")
        self.assertEqual(calculate(".5+.5"), "1")

    def test_division_precision(self):
        self.assertEqual(calculate("1/3"), "0." + "3" * 28)

    def test_size_and_literal_limits(self):
        self.assertEqual(calculate("11" + "+1" * 59), "70")
        self.assertEqual(calculate("999999999999+1"), "1000000000000")
        self.assertInvalid("1+" * 60 + "1")
        self.assertInvalid("9999999999999")
        self.assertInvalid("0000000000000")

    def test_depth_is_bounded(self):
        self.assertEqual(calculate("(" * 32 + "1" + ")" * 32), "1")
        self.assertInvalid("(" * 33 + "1" + ")" * 33)
        self.assertInvalid("-" * 33 + "1")

    def test_malformed_expressions_are_rejected(self):
        cases = [
            "",
            " ",
            "1+",
            "+",
            "()",
            "(1+2",
            "1+2)",
            "2(3)",
            "1..2",
            "1.",
            ".",
            "1e3",
            "1,000",
            "1\t+2",
            "1\n+2",
            "2**3",
            "1//2",
            "abc",
            "1 2",
            "١+1",
            "1²",
        ]
        for expression in cases:
            with self.subTest(expression=expression):
                self.assertInvalid(expression)

    def test_zero_division_uses_the_generic_error(self):
        for expression in [
            "1/0",
            "0/0",
            "-5/0.0",
            "1/(2-2)",
            "1/(-0)",
            "1/(0.0)",
        ]:
            with self.subTest(expression=expression):
                self.assertInvalid(expression)

    def test_injection_strings_are_rejected(self):
        payloads = [
            "__import__('os').system('echo pwned')",
            "open('secret').read()",
            "().__class__.__bases__",
            "1; import os",
            "1 or 2",
            "lambda: 1",
            "1+__builtins__",
        ]
        for expression in payloads:
            with self.subTest(expression=expression):
                self.assertInvalid(expression)

    def test_non_string_input_is_rejected(self):
        for value in [None, 123, b"1+2", ["1+2"]]:
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    calculate(value)


if __name__ == "__main__":
    unittest.main()
