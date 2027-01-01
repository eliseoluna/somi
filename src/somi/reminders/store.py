"""Local schedule. Times are Unix seconds, recurrence follows local wall time."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
import sqlite3


@dataclass(frozen=True)
class Alert:
    id: int
    kind: str
    label: str
    due: float
    repeat: int


def next_occurrence(due, days, now):
    """Skip missed repetitions while preserving the requested local hour."""
    start = datetime.fromtimestamp(due)
    elapsed = (datetime.fromtimestamp(now).date() - start.date()).days
    candidate = start + timedelta(days=max(1, elapsed // days) * days)
    while candidate.timestamp() <= now:
        candidate += timedelta(days=days)
    return candidate.timestamp()


class Schedule:
    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def _db(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.touch(mode=0o600)
        with closing(sqlite3.connect(self.path, timeout=0.5)) as db, db:
            db.execute("PRAGMA secure_delete = ON")
            db.execute("""CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL, label TEXT NOT NULL, due REAL NOT NULL,
                repeat INTEGER NOT NULL, retry REAL NOT NULL DEFAULT 0,
                UNIQUE(kind, label, due, repeat)
            )""")
            yield db

    def add(self, kind, label, due, repeat=0):
        if kind not in ("timer", "reminder") or repeat not in (0, 1, 7):
            raise ValueError("Invalid alert")
        with self._db() as db:
            cursor = db.execute("INSERT OR IGNORE INTO alerts(kind,label,due,repeat) VALUES(?,?,?,?)",
                                (kind, label, due, repeat))
            return cursor.rowcount == 1

    def upcoming(self, kind=None, *, limit=-1, offset=0):
        if not self.path.exists():
            return []
        with self._db() as db:
            rows = db.execute("""SELECT id,kind,label,due,repeat FROM alerts
                WHERE (? IS NULL OR kind=?) ORDER BY due,id LIMIT ? OFFSET ?""",
                              (kind, kind, limit, offset))
            return [Alert(*row) for row in rows]

    def cancel(self, alert):
        with self._db() as db:
            return db.execute("DELETE FROM alerts WHERE id=? AND due=?",
                              (alert.id, alert.due)).rowcount == 1

    def cancel_pending(self, item_id, due, now):
        with self._db() as db:
            return db.execute("DELETE FROM alerts WHERE id=? AND due=? AND retry<=?",
                              (item_id, due, now)).rowcount == 1

    def next_due(self):
        if not self.path.exists():
            return None
        with self._db() as db:
            return db.execute("SELECT min(max(due,retry)) FROM alerts").fetchone()[0]

    def claim(self, now):
        """Reserve one due alert. A failed or interrupted delivery can retry later."""
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""SELECT id,kind,label,due,repeat FROM alerts
                WHERE due<=? AND retry<=? ORDER BY due,id LIMIT 1""", (now, now)).fetchone()
            if row:
                db.execute("UPDATE alerts SET retry=? WHERE id=?", (now + 120, row[0]))
                return Alert(*row)

    def delivered(self, alert, now):
        if not alert.repeat:
            self.cancel(alert)
            return
        due = next_occurrence(alert.due, alert.repeat, now)
        with self._db() as db:
            db.execute("UPDATE alerts SET due=?, retry=0 WHERE id=? AND due=?",
                       (due, alert.id, alert.due))
