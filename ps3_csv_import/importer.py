"""Stream a CSV of users into SQLite.

Design:
* streams the file row by row (constant memory for any file size),
* validates each row; bad rows go to a ``*.rejects.csv`` file with the line
  number and reason instead of aborting the import,
* de-duplicates on the normalised email (a UNIQUE constraint backs this up),
* writes in batches inside one transaction: all or nothing,
* upsert semantics, so re-running the same file is safe (idempotent).
"""

from __future__ import annotations

import csv
import logging
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

from common.db import migrate
from common.logging_utils import mask_email
from ps3_csv_import.validation import RowError, User, validate_row

log = logging.getLogger(__name__)

MAX_FILE_BYTES = 200 * 1024 * 1024
BATCH_SIZE = 1000
REQUIRED = {"name", "email"}

MIGRATIONS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id         INTEGER PRIMARY KEY,
        name       TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 120),
        email      TEXT NOT NULL UNIQUE COLLATE NOCASE CHECK (length(email) <= 254 AND instr(email, '@') > 1),
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
        updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
    );
    """,
]

UPSERT_SQL = """
INSERT INTO users (name, email) VALUES (?, ?)
ON CONFLICT(email) DO UPDATE SET
    name = excluded.name,
    updated_at = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
WHERE users.name IS NOT excluded.name
"""


@dataclass
class ImportReport:
    rows_read: int = 0
    inserted_or_updated: int = 0
    duplicates_in_file: int = 0
    rejected: int = 0
    rejects_path: Path | None = None
    errors: list[str] = field(default_factory=list)


def init_schema(conn: sqlite3.Connection) -> None:
    migrate(conn, MIGRATIONS)


def import_users(conn: sqlite3.Connection, csv_path: str | Path, dry_run: bool = False) -> ImportReport:
    csv_path = Path(csv_path)
    size = csv_path.stat().st_size
    if size > MAX_FILE_BYTES:
        raise ValueError(f"{csv_path} is {size} bytes; limit is {MAX_FILE_BYTES}")

    report = ImportReport()
    seen: set[str] = set()
    batch: list[tuple[str, str]] = []
    rejects: list[dict[str, str]] = []

    # utf-8-sig strips the BOM Excel adds; newline="" is required by the csv module
    with csv_path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        headers = {h.strip().lower() for h in (reader.fieldnames or [])}
        missing = REQUIRED - headers
        if missing:
            raise ValueError(f"CSV is missing required column(s): {', '.join(sorted(missing))}")

        try:
            conn.execute("BEGIN")
            for line_no, raw in enumerate(reader, start=2):  # line 1 is the header
                report.rows_read += 1
                row = {(k or "").strip().lower(): v for k, v in raw.items()}
                try:
                    user: User = validate_row(row)
                except RowError as exc:
                    report.rejected += 1
                    rejects.append({"line": str(line_no), "reason": str(exc)})
                    continue

                if user.email in seen:
                    report.duplicates_in_file += 1
                    log.debug("duplicate %s on line %d", mask_email(user.email), line_no)
                    continue
                seen.add(user.email)
                batch.append((user.name, user.email))

                if len(batch) >= BATCH_SIZE:
                    conn.executemany(UPSERT_SQL, batch)
                    report.inserted_or_updated += len(batch)
                    batch.clear()

            if batch:
                conn.executemany(UPSERT_SQL, batch)
                report.inserted_or_updated += len(batch)

            if dry_run:
                conn.execute("ROLLBACK")
            else:
                conn.execute("COMMIT")
        except Exception:
            conn.execute("ROLLBACK")
            raise

    if rejects:
        # The rejects file stores line numbers and reasons only (no raw PII),
        # so it can be shared with whoever owns the source data.
        report.rejects_path = csv_path.with_suffix(".rejects.csv")
        with report.rejects_path.open("w", newline="", encoding="utf-8") as out:
            w = csv.DictWriter(out, fieldnames=["line", "reason"])
            w.writeheader()
            w.writerows(rejects)
    return report
