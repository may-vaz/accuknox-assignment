"""SQLite connection helper with safe defaults.

* foreign keys ON (SQLite defaults them OFF),
* WAL journal so readers do not block the writer,
* busy_timeout instead of immediate "database is locked" failures,
* a tiny versioned migration runner (PRAGMA user_version) so the schema can
  evolve without dropping data.

All SQL in this repository uses ``?`` placeholders; values are never
formatted into SQL strings.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from pathlib import Path


def connect(path: str | Path) -> sqlite3.Connection:
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA busy_timeout = 5000")
    return conn


def migrate(conn: sqlite3.Connection, migrations: Sequence[str]) -> int:
    """Apply migrations whose index is >= the stored user_version.

    ``migrations[0]`` brings the schema to version 1, and so on. Each step runs
    in its own transaction, so a failure leaves the database at the last good
    version.
    """
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    for version, script in enumerate(migrations[current:], start=current + 1):
        with conn:  # commit on success, roll back on error
            conn.executescript(f"BEGIN;\n{script}\nPRAGMA user_version = {int(version)};\nCOMMIT;")
    return conn.execute("PRAGMA user_version").fetchone()[0]
