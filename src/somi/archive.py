"""Opt-in local storage for completed conversation turns."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3


class Archive:
    def __init__(self, path: Path, days: int):
        if not 0 <= days <= 365:
            raise ValueError("history.retention_days must be between 0 and 365.")
        self.path = path
        self.days = days

    @contextmanager
    def _transaction(self, now: int):
        if not self.days:
            raise ValueError("History storage is disabled.")
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch(mode=0o600)
        with closing(sqlite3.connect(self.path, timeout=0.25)) as db, db:
            db.execute("PRAGMA secure_delete = ON")
            db.execute("""CREATE TABLE IF NOT EXISTS turns (
                id INTEGER PRIMARY KEY, created INTEGER NOT NULL,
                question TEXT NOT NULL, answer TEXT NOT NULL
            )""")
            db.execute("DELETE FROM turns WHERE created <= ?", (now - self.days * 86400,))
            yield db

    def append(self, question: str, answer: str, now: int) -> None:
        with self._transaction(now) as db:
            db.execute("INSERT INTO turns(created, question, answer) VALUES (?, ?, ?)",
                       (now, question, answer))

    def recent(self, limit: int, now: int) -> list[tuple[str, str]]:
        if limit < 0:
            raise ValueError("Negative history limit.")
        with self._transaction(now) as db:
            rows = db.execute(
                "SELECT question, answer FROM turns ORDER BY created DESC, id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return rows[::-1]

    def clear(self) -> None:
        if self.path.exists():
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("PRAGMA secure_delete = ON")
                db.execute("DROP TABLE IF EXISTS turns")

    def preview(self, limit: int, now: int) -> list[tuple[str, str]]:
        """Read newest display excerpts without creating, pruning or recalling history."""
        if not self.path.is_file():
            return []
        with closing(sqlite3.connect(self.path.resolve().as_uri() + "?mode=ro", uri=True, timeout=0.25)) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'turns'").fetchone():
                return []
            return db.execute(
                """SELECT substr(question, 1, 1200), substr(answer, 1, 2400)
                   FROM turns WHERE ? = 0 OR created > ? ORDER BY created DESC, id DESC LIMIT ?""",
                (self.days, now - self.days * 86400, limit),
            ).fetchall()
