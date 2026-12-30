"""Focused tests for the condition function."""

import unittest

from somi.tools.weather.conditions import condition


class ConditionTests(unittest.TestCase):
    def assert_matches(self, expected: dict[int, str]) -> None:
        for code, description in expected.items():
            with self.subTest(code=code):
                self.assertEqual(condition(code), description)

    def test_clear_cloud_and_fog(self) -> None:
        self.assert_matches({
            0: "Clear skies", 1: "Mainly clear", 2: "Partly cloudy",
            3: "Overcast", 45: "Fog", 48: "Depositing rime fog",
        })

    def test_drizzle(self) -> None:
        self.assert_matches({
            51: "Light drizzle", 53: "Moderate drizzle", 55: "Dense drizzle",
            56: "Light freezing drizzle", 57: "Dense freezing drizzle",
        })

    def test_rain(self) -> None:
        self.assert_matches({
            61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
            66: "Light freezing rain", 67: "Heavy freezing rain",
        })

    def test_snow(self) -> None:
        self.assert_matches({
            71: "Slight snow fall", 73: "Moderate snow fall",
            75: "Heavy snow fall", 77: "Snow grains",
        })

    def test_showers(self) -> None:
        self.assert_matches({
            80: "Slight rain showers", 81: "Moderate rain showers",
            82: "Violent rain showers", 85: "Slight snow showers",
            86: "Heavy snow showers",
        })

    def test_thunderstorm_and_hail(self) -> None:
        self.assert_matches({
            95: "Thunderstorms", 96: "Thunderstorms with slight hail",
            99: "Thunderstorms with heavy hail",
        })

    def test_unknown_code_raises_generic_value_error(self) -> None:
        for code in (-1, 7, 100):
            with self.subTest(code=code):
                with self.assertRaisesRegex(ValueError, r"^Unknown WMO weather code: "):
                    condition(code)


if __name__ == "__main__":
    unittest.main()
