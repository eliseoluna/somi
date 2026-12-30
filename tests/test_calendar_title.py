import unittest

from somi.calendar.title import spoken_title


class SpokenTitleTests(unittest.TestCase):
    def test_plain_text_and_whitespace_are_normalized(self):
        self.assertEqual(
            spoken_title("  Team\u00a0sync \t\n meeting  "),
            "Team sync meeting",
        )

    def test_removes_http_https_and_www_urls(self):
        self.assertEqual(
            spoken_title(
                "Join https://clinic.example/visit?q=1 or www.example.org/demo today"
            ),
            "Join or today",
        )

    def test_removes_email_addresses(self):
        self.assertEqual(
            spoken_title("Contact a.b+tag@example.co.uk or visit www.example.com"),
            "Contact or visit",
        )
        self.assertEqual(spoken_title("Reach team@www.example.com now"), "Reach now")

    def test_removes_control_and_format_characters(self):
        self.assertEqual(
            spoken_title("Dr.\x00 Noor\u200b\u202e \ufeffappointment"),
            "Dr. Noor appointment",
        )

    def test_bounds_to_64_characters_at_word_boundary(self):
        result = spoken_title(" ".join(["appointment"] * 10))
        self.assertEqual(result, " ".join(["appointment"] * 5))
        self.assertLessEqual(len(result), 64)

    def test_bounds_long_word_at_64_characters(self):
        self.assertEqual(spoken_title("x" * 80), "x" * 64)
        self.assertEqual(spoken_title("a" * 64 + " tail"), "a" * 64)

    def test_falls_back_when_no_alphanumerics_remain(self):
        values = ("", "   \t\n", "!!! ---", "\x00\u200b", "https://example.com", "🎉")
        for value in values:
            with self.subTest(value=value):
                self.assertEqual(spoken_title(value), "Untitled event")


if __name__ == "__main__":
    unittest.main()
