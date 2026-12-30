import unittest
from somi.dev import single_line


class SingleLineTests(unittest.TestCase):
    def test_collapses_whitespace_and_strips(self):
        self.assertEqual(single_line(" \n\t alpha\r\n beta \t "), "alpha beta")

    def test_replaces_ansi_escape(self):
        self.assertEqual(single_line("safe\x1btext"), "safe text")

    def test_replaces_c1_controls(self):
        controls = "".join(chr(c) for c in range(0x80, 0xA0))
        self.assertEqual(single_line(f"a{controls}b"), "a b")

    def test_replaces_bidi_controls(self):
        for ch in "\u061c\u200e\u200f\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069":
            self.assertEqual(single_line(f"a{ch}b"), "a b")

    def test_preserves_printable_unicode(self):
        self.assertEqual(single_line("  café Ελληνικά 漢字  "), "café Ελληνικά 漢字")


if __name__ == "__main__":
    unittest.main()
