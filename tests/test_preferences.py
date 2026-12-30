"""Unit tests for preferences.style_prompt."""

import unittest

from somi.preferences import style_prompt

_EXPECTED_TONES = {
    "warm": "Use a warm, friendly tone.",
    "direct": "Use a direct, concise tone.",
    "playful": "Use a playful, upbeat tone.",
}

_EXPECTED_LENGTHS = {
    "standard": "Respond in two or three sentences.",
    "brief": "Respond in one sentence.",
    "detailed": "Respond in up to six sentences.",
}

_EXPECTED_UNITS = {
    "metric": "Use metric units.",
    "imperial": "Use imperial units.",
}


class StylePromptTests(unittest.TestCase):
    def test_neutral_and_default_are_omitted(self):
        self.assertEqual(
            style_prompt("neutral", "standard", "default"),
            "Respond in two or three sentences.",
        )

    def test_valid_combinations_return_fixed_instructions_in_order(self):
        for tone in ("neutral", "warm", "direct", "playful"):
            for length in ("standard", "brief", "detailed"):
                for units in ("default", "metric", "imperial"):
                    with self.subTest(tone=tone, length=length, units=units):
                        expected = []
                        if tone != "neutral":
                            expected.append(_EXPECTED_TONES[tone])
                        expected.append(_EXPECTED_LENGTHS[length])
                        if units != "default":
                            expected.append(_EXPECTED_UNITS[units])
                        self.assertEqual(
                            style_prompt(tone, length, units),
                            " ".join(expected),
                        )

    def test_inputs_are_trimmed_and_lowercased(self):
        self.assertEqual(
            style_prompt("\tPLaYfUl ", " DETAILED\n", "  IMPERIAL"),
            "Use a playful, upbeat tone. "
            "Respond in up to six sentences. "
            "Use imperial units.",
        )
        self.assertEqual(
            style_prompt(" Neutral ", " BRIEF ", " Default "),
            "Respond in one sentence.",
        )

    def test_invalid_inputs_raise_field_error_without_echoing_value(self):
        valid = {"tone": "warm", "length": "brief", "units": "metric"}
        cases = (
            ("tone", "sarcastic"),
            ("tone", ""),
            ("tone", None),
            ("length", "verbose"),
            ("length", "default"),
            ("length", "   "),
            ("length", 3),
            ("units", "furlongs"),
            ("units", "\t"),
            ("units", ["metric"]),
        )
        for field, invalid_value in cases:
            with self.subTest(field=field, invalid_value=invalid_value):
                arguments = {**valid, field: invalid_value}
                with self.assertRaises(ValueError) as caught:
                    style_prompt(**arguments)
                message = str(caught.exception).lower()
                self.assertIn(field, message)
                if isinstance(invalid_value, str) and invalid_value.strip():
                    self.assertNotIn(invalid_value.strip().lower(), message)


if __name__ == "__main__":
    unittest.main()
