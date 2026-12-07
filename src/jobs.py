"""Store dispatch requests and publish CSV results conditionally in SQLite."""

import csv
from io import StringIO
import sqlite3

CALLS = [("north", "N-17", "inspection"), ("south", "S-04", "repair")]


class Jobs:
    """Persist work before notification and keep each report with its request."""

    def __init__(self, path):
        """Open the request journal and register its pending index."""
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sector TEXT NOT NULL,
                artifact TEXT
            );
            CREATE INDEX IF NOT EXISTS pending ON jobs(id) WHERE artifact IS NULL;
        """)

    def submit(self, sector, notify=None):
        """Persist a request and then send its optional in-memory notification."""
        with self.db:
            key = self.db.execute("INSERT INTO jobs(sector) VALUES (?)", (sector,)).lastrowid
        if notify is not None:
            notify(key)
        return key

    def scan(self):
        """Find the oldest pending request from its partial index."""
        row = self.db.execute("SELECT id FROM jobs WHERE artifact IS NULL ORDER BY id LIMIT 1").fetchone()
        return row[0] if row is not None else None

    def work(self, key, before_publish=None):
        """Generate the CSV and publish it if its original request still exists."""
        pending = self.db.execute("SELECT sector FROM jobs WHERE id=? AND artifact IS NULL", (key,)).fetchone()
        if pending is None:
            return False
        sector, = pending
        stream = StringIO(newline="")
        output = csv.writer(stream, lineterminator="\n")
        output.writerow(("id", "kind"))
        output.writerows((identifier, kind) for area, identifier, kind in CALLS if area == sector)
        if before_publish is not None:
            before_publish()
        with self.db:
            changed = self.db.execute(
                "UPDATE jobs SET artifact=? WHERE id=? AND artifact IS NULL",
                (stream.getvalue(), key))
        return changed.rowcount == 1

    def delete(self, key):
        """Remove a request and its downloadable artifact in one transaction."""
        with self.db:
            self.db.execute("DELETE FROM jobs WHERE id=?", (key,))

    def download(self, key):
        """Return the published CSV if it is available."""
        row = self.db.execute("SELECT artifact FROM jobs WHERE id=?", (key,)).fetchone()
        return row[0] if row is not None else None
