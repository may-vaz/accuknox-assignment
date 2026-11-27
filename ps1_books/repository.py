"""SQLite persistence for books."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable

from common.db import migrate
from ps1_books.models import Book

MIGRATIONS = [
    # v1
    """
    CREATE TABLE IF NOT EXISTS books (
        id               INTEGER PRIMARY KEY,
        source_key       TEXT    NOT NULL UNIQUE,
        title            TEXT    NOT NULL CHECK (length(title) BETWEEN 1 AND 500),
        author           TEXT    NOT NULL,
        publication_year INTEGER CHECK (publication_year IS NULL OR publication_year BETWEEN 1000 AND 2100),
        fetched_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
        updated_at       TEXT    NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
    );
    CREATE INDEX IF NOT EXISTS idx_books_author ON books(author);
    CREATE INDEX IF NOT EXISTS idx_books_year   ON books(publication_year);
    """,
]


def init_schema(conn: sqlite3.Connection) -> None:
    migrate(conn, MIGRATIONS)


def upsert_books(conn: sqlite3.Connection, books: Iterable[Book]) -> int:
    """Insert new books and refresh existing ones in a single transaction.

    Idempotent: running the same fetch twice leaves one row per source_key.
    """
    rows = [(b.source_key, b.title, b.author, b.publication_year) for b in books]
    with conn:
        conn.executemany(
            """
            INSERT INTO books (source_key, title, author, publication_year)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(source_key) DO UPDATE SET
                title            = excluded.title,
                author           = excluded.author,
                publication_year = excluded.publication_year,
                updated_at       = strftime('%Y-%m-%dT%H:%M:%SZ', 'now')
            """,
            rows,
        )
    return len(rows)


def list_books(
    conn: sqlite3.Connection,
    author_contains: str | None = None,
    order_by: str = "year",
    limit: int = 100,
) -> list[sqlite3.Row]:
    # ORDER BY cannot be parameterised, so it comes from a fixed allow-list.
    order_sql = {
        "year": "publication_year IS NULL, publication_year, title",
        "title": "title COLLATE NOCASE",
        "author": "author COLLATE NOCASE, title",
    }.get(order_by)
    if order_sql is None:
        raise ValueError(f"order_by must be one of year, title, author (got {order_by!r})")

    sql = "SELECT title, author, publication_year FROM books"
    params: list[object] = []
    if author_contains:
        sql += " WHERE author LIKE ? ESCAPE '\\'"
        escaped = author_contains.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        params.append(f"%{escaped}%")
    sql += f" ORDER BY {order_sql} LIMIT ?"
    params.append(int(limit))
    return conn.execute(sql, params).fetchall()
