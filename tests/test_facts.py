import unittest

from somi.facts import select_facts


class SelectFactsTest(unittest.TestCase):
    def test_preserves_request_order_and_trims_values(self):
        facts = {
            "beta": "  second  ",
            "alpha": "first",
            "gamma": " third ",
            "unused": "ignored",
        }
        result = select_facts(facts, ["gamma", "alpha"])
        self.assertEqual(result, {"gamma": "third", "alpha": "first"})
        self.assertEqual(list(result), ["gamma", "alpha"])
        self.assertEqual(facts["beta"], "  second  ")

    def test_accepts_empty_selection_and_three_keys(self):
        facts = {"a": "1", "b": "2", "c": "3", "d": "4"}
        self.assertEqual(select_facts(facts, []), {})
        self.assertEqual(
            select_facts(facts, ["d", "b", "a"]),
            {"d": "4", "b": "2", "a": "1"},
        )

    def test_accepts_identifier_boundaries(self):
        longest = "a" + "b0_" * 10 + "c"
        self.assertEqual(len(longest), 32)
        facts = {"a": "one", longest: "two", "a_0": "three"}
        self.assertEqual(
            select_facts(facts, ["a", longest, "a_0"]),
            {"a": "one", longest: "two", "a_0": "three"},
        )

    def test_accepts_valid_value_boundaries(self):
        longest = "x" * 120
        facts = {
            "min": " a ",
            "max": "  " + longest + "  ",
            "inner": " two  words ",
        }
        self.assertEqual(
            select_facts(facts, ["min", "max", "inner"]),
            {"min": "a", "max": longest, "inner": "two  words"},
        )
        unicode_value = select_facts({"u": " café 😀 "}, ["u"])
        self.assertEqual(unicode_value, {"u": "café 😀"})

    def test_rejects_invalid_identifiers_and_non_string_keys(self):
        bad_keys = ["", "A", "1a", "_a", "a-b", "a b", "a\n", "\u00e9", "a" * 33]
        facts = {key: "value" for key in bad_keys}
        for key in bad_keys:
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    select_facts(facts, [key])
        for key in (1, None, b"a"):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    select_facts({"a": "value"}, [key])

    def test_rejects_duplicates_unknown_keys_and_too_many_keys(self):
        facts = {"a": "1", "b": "2", "c": "3", "d": "4"}
        invalid = (
            ["a", "a"],
            ["a", "missing"],
            ["d", "c", "b", "a"],
        )
        for keys in invalid:
            with self.subTest(keys=keys):
                with self.assertRaises(ValueError):
                    select_facts(facts, keys)

    def test_rejects_non_dict_and_non_list_inputs(self):
        cases = (
            (None, []),
            ([], []),
            ({}, None),
            ({}, ("a",)),
            ({"a": "x"}, "a"),
        )
        for facts, keys in cases:
            with self.subTest(facts=facts, keys=keys):
                with self.assertRaises(ValueError):
                    select_facts(facts, keys)

    def test_rejects_non_string_values(self):
        for value in (None, 0, True, 1.5, b"bytes", ["list"], {"x": "y"}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    select_facts({"a": value}, ["a"])

    def test_rejects_empty_or_too_long_values(self):
        for value in ("", "   ", "x" * 121, "  " + "x" * 121 + "  "):
            with self.subTest(length=len(value)):
                with self.assertRaises(ValueError):
                    select_facts({"a": value}, ["a"])

    def test_rejects_controls_and_non_printable_characters_before_trim(self):
        bad_values = (
            "line1\nline2",
            "line1\r\nline2",
            "trailing\n",
            "\tleading",
            "\x00nul",
            "del\x7f",
            "vertical\vtab",
            "form\ffeed",
            "next\u0085line",
            "separator\u2028line",
        )
        for value in bad_values:
            with self.subTest(value=repr(value)):
                with self.assertRaises(ValueError):
                    select_facts({"a": value}, ["a"])

    def test_ignores_unselected_entries(self):
        facts = {
            "selected": "  ok  ",
            "bad_type": 42,
            "empty": "",
            "too_long": "x" * 500,
            "controls": "\n\t\x00",
        }
        self.assertEqual(select_facts(facts, ["selected"]), {"selected": "ok"})

    def test_does_not_mutate_inputs(self):
        facts = {"a": " one ", "b": "two"}
        keys = ["b", "a"]
        result = select_facts(facts, keys)
        self.assertEqual(facts, {"a": " one ", "b": "two"})
        self.assertEqual(keys, ["b", "a"])
        self.assertEqual(result, {"b": "two", "a": "one"})
        result["b"] = "changed"
        self.assertEqual(facts["b"], "two")

    def test_errors_are_generic_value_errors_without_input_data(self):
        with self.assertRaises(ValueError) as caught:
            select_facts({"known": "safe-value"}, ["secret_missing_key"])
        self.assertIs(type(caught.exception), ValueError)
        self.assertEqual(str(caught.exception), "invalid input")
        self.assertNotIn("secret_missing_key", str(caught.exception))
        self.assertNotIn("safe-value", str(caught.exception))

        with self.assertRaises(ValueError) as caught:
            select_facts({"a": "secret-value\n"}, ["a"])
        self.assertIs(type(caught.exception), ValueError)
        self.assertEqual(str(caught.exception), "invalid input")
        self.assertNotIn("secret-value", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
