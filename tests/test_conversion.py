import unittest

from somi.tools.conversion import convert


class TestKnownConversions(unittest.TestCase):
    def _assert_cases(self, cases):
        for value, source, target, expected in cases:
            with self.subTest(value=value, source=source, target=target):
                self.assertEqual(convert(value, source, target), expected)

    def test_temperature(self):
        self._assert_cases(
            [
                ("0", "celsius", "fahrenheit", "32"),
                ("100", "celsius", "fahrenheit", "212"),
                ("-40", "celsius", "fahrenheit", "-40"),
                ("1", "celsius", "fahrenheit", "33.8"),
                ("37", "celsius", "fahrenheit", "98.6"),
                ("20", "celsius", "kelvin", "293.15"),
                ("0", "celsius", "kelvin", "273.15"),
                ("-10", "celsius", "fahrenheit", "14"),
                ("-10", "celsius", "kelvin", "263.15"),
                ("32", "fahrenheit", "celsius", "0"),
                ("212", "fahrenheit", "celsius", "100"),
                ("98.6", "fahrenheit", "celsius", "37"),
                ("32", "fahrenheit", "kelvin", "273.15"),
                ("0", "kelvin", "celsius", "-273.15"),
                ("0", "kelvin", "fahrenheit", "-459.67"),
                ("273.15", "kelvin", "celsius", "0"),
                ("273.15", "kelvin", "fahrenheit", "32"),
                ("300", "kelvin", "celsius", "26.85"),
                ("300", "kelvin", "fahrenheit", "80.33"),
                ("12.5", "celsius", "celsius", "12.5"),
                ("-273.15", "celsius", "kelvin", "0"),
                ("-273.15", "celsius", "fahrenheit", "-459.67"),
                ("-459.67", "fahrenheit", "kelvin", "0"),
                ("-459.67", "fahrenheit", "celsius", "-273.15"),
            ]
        )

    def test_length(self):
        self._assert_cases(
            [
                ("1", "km", "m", "1000"),
                ("1", "m", "km", "0.001"),
                ("1", "mi", "km", "1.609344"),
                ("1.609344", "km", "mi", "1"),
                ("1", "km", "mi", "0.621371"),
                ("5", "km", "mi", "3.106856"),
                ("1", "m", "ft", "3.28084"),
                ("1", "ft", "m", "0.3048"),
                ("2", "ft", "m", "0.6096"),
                ("1", "mi", "ft", "5280"),
                ("5280", "ft", "mi", "1"),
                ("1", "km", "ft", "3280.839895"),
                ("100", "m", "ft", "328.08399"),
                ("1.5", "km", "m", "1500"),
                ("-1", "km", "m", "-1000"),
                ("0", "km", "mi", "0"),
                (".5", "m", "km", "0.0005"),
                ("3", "km", "km", "3"),
            ]
        )

    def test_mass(self):
        self._assert_cases(
            [
                ("1", "kg", "lb", "2.204623"),
                ("1", "lb", "kg", "0.453592"),
                ("2", "lb", "kg", "0.907185"),
                ("10", "lb", "kg", "4.535924"),
                ("100", "kg", "lb", "220.462262"),
                ("0", "kg", "lb", "0"),
                ("-1", "kg", "lb", "-2.204623"),
                ("2", "kg", "kg", "2"),
            ]
        )

    def test_rounding_and_trimming(self):
        self._assert_cases(
            [
                ("1", "fahrenheit", "celsius", "-17.222222"),
                ("2", "fahrenheit", "celsius", "-16.666667"),
                ("1.2300000", "m", "km", "0.00123"),
                ("0.000001", "km", "m", "0.001"),
                ("1.2345665", "m", "m", "1.234567"),
                ("-1.2345665", "m", "m", "-1.234567"),
                ("0.0000004", "m", "m", "0"),
                ("-0.0000004", "m", "m", "0"),
            ]
        )

    def test_input_boundaries(self):
        self._assert_cases(
            [
                ("999999999999", "m", "km", "999999999.999"),
                ("1234567890.12", "m", "m", "1234567890.12"),
                ("000000000001", "m", "km", "0.001"),
                ("+12.5", "m", "m", "12.5"),
            ]
        )


class TestErrors(unittest.TestCase):
    def _assert_rejected(self, value, source, target):
        with self.assertRaisesRegex(ValueError, r"^invalid conversion$"):
            convert(value, source, target)

    def test_invalid_numbers(self):
        values = [
            "",
            " ",
            " 1",
            "1 ",
            "1e3",
            "1E3",
            "1e-3",
            "nan",
            "NaN",
            "inf",
            "-inf",
            "1,000",
            "1.2.3",
            "--1",
            "+-1",
            ".",
            "+",
            "-",
            "1.",
            "12a",
            "0x10",
            "\uff11",
        ]
        for value in values:
            with self.subTest(value=value):
                self._assert_rejected(value, "m", "km")

    def test_thirteen_digit_numbers_rejected(self):
        for value in ("1234567890123", "1234567890.123", "0000000000000"):
            with self.subTest(value=value):
                self._assert_rejected(value, "m", "km")

    def test_invalid_units(self):
        cases = [
            ("1", "C", "fahrenheit"),
            ("1", "celsius", "F"),
            ("1", "meters", "km"),
            ("1", "km", "miles"),
            ("1", "kg", "lbs"),
            ("1", "meter", "km"),
            ("1", "", "m"),
            ("1", "m", ""),
        ]
        for value, source, target in cases:
            with self.subTest(source=source, target=target):
                self._assert_rejected(value, source, target)

    def test_cross_dimension(self):
        cases = [
            ("1", "celsius", "m"),
            ("1", "fahrenheit", "kg"),
            ("1", "kelvin", "mi"),
            ("1", "km", "kg"),
            ("1", "lb", "ft"),
            ("1", "m", "celsius"),
        ]
        for value, source, target in cases:
            with self.subTest(source=source, target=target):
                self._assert_rejected(value, source, target)

    def test_below_absolute_zero(self):
        cases = [
            ("-0.000001", "kelvin", "celsius"),
            ("-1", "kelvin", "kelvin"),
            ("-273.16", "celsius", "kelvin"),
            ("-273.16", "celsius", "celsius"),
            ("-300", "celsius", "fahrenheit"),
            ("-459.68", "fahrenheit", "celsius"),
            ("-500", "fahrenheit", "kelvin"),
        ]
        for value, source, target in cases:
            with self.subTest(value=value, source=source, target=target):
                self._assert_rejected(value, source, target)

    def test_non_string_arguments(self):
        self._assert_rejected(None, "m", "km")
        self._assert_rejected("1", None, "km")
        self._assert_rejected("1", "m", None)


if __name__ == "__main__":
    unittest.main()
