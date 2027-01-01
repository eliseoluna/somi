import tempfile
import unittest
from pathlib import Path

from somi.archive import Archive


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "archive.sqlite3"

    def test_reopening_preserves_entries(self):
        archive = Archive(self.path, days=7)
        archive.append("first question", "first answer", 1_700_000_000)
        archive.append("second question", "second answer", 1_700_000_010)

        reopened = Archive(self.path, days=7)
        self.assertEqual(
            reopened.recent(10, 1_700_000_020),
            [
                ("first question", "first answer"),
                ("second question", "second answer"),
            ],
        )

    def test_unicode_and_sql_punctuation_round_trip(self):
        question = "Why did 'Ada' ask: \"DROP TABLE archive; --\"? 😀 東京"
        answer = "Because (1 + 1) = 2; INSERT INTO archive VALUES ('x', 'y'); 你好 ✓"
        now = 1_700_000_000

        archive = Archive(self.path, days=1)
        archive.append(question, answer, now)

        self.assertEqual(archive.recent(1, now), [(question, answer)])

    def test_expiry_is_inclusive_at_exact_retention_age(self):
        days = 2
        timestamp = 1_700_000_000
        retention = days * 86400
        archive = Archive(self.path, days=days)
        archive.append("question", "answer", timestamp)

        self.assertEqual(
            archive.recent(10, timestamp + retention - 1),
            [("question", "answer")],
        )
        self.assertEqual(archive.recent(10, timestamp + retention), [])

    def test_same_second_entries_keep_insertion_order_and_newest_limit(self):
        timestamp = 1_700_000_000
        archive = Archive(self.path, days=7)
        archive.append("q1", "a1", timestamp)
        archive.append("q2", "a2", timestamp)
        archive.append("q3", "a3", timestamp + 1)
        now = timestamp + 10

        self.assertEqual(
            archive.recent(3, now),
            [("q1", "a1"), ("q2", "a2"), ("q3", "a3")],
        )
        self.assertEqual(
            archive.recent(2, now),
            [("q2", "a2"), ("q3", "a3")],
        )
        self.assertEqual(archive.recent(1, now), [("q3", "a3")])

    def test_clear_removes_entries_including_after_reopening(self):
        timestamp = 1_700_000_000
        archive = Archive(self.path, days=7)
        archive.append("old question", "old answer", timestamp)
        archive.append("another question", "another answer", timestamp + 1)

        archive.clear()

        self.assertEqual(archive.recent(10, timestamp + 2), [])
        reopened = Archive(self.path, days=7)
        self.assertEqual(reopened.recent(10, timestamp + 2), [])

        reopened.append("new question", "new answer", timestamp + 3)
        self.assertEqual(
            reopened.recent(10, timestamp + 4),
            [("new question", "new answer")],
        )


    def test_preview_is_read_only_and_filters_expired_turns(self):
        archive = Archive(self.path, days=7)
        self.assertEqual(archive.preview(20, 100), [])
        self.assertFalse(self.path.exists())
        archive.append("old", "reply", 1)
        original = self.path.read_bytes()
        self.assertEqual(archive.preview(20, 800000), [])
        self.assertEqual(Archive(self.path, days=0).preview(20, 800000), [("old", "reply")])
        self.assertEqual(self.path.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
