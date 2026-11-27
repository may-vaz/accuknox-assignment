"""Book model and validation of raw API records.

The API is an untrusted source: every field is type-checked, trimmed and
length-limited before it reaches the database. Records that fail validation
are skipped and counted rather than crashing the run.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass
from typing import Any

MAX_TITLE = 500
MAX_AUTHOR = 300
MIN_YEAR = 1000  # Open Library holds some very old works; anything earlier is noise


@dataclass(frozen=True, slots=True)
class Book:
    source_key: str  # stable upstream id, e.g. "/works/OL45804W"; used for de-duplication
    title: str
    author: str
    publication_year: int | None


def _clean_text(value: Any, max_len: int) -> str | None:
    if not isinstance(value, str):
        return None
    # collapse whitespace and drop control characters (log / terminal injection)
    text = " ".join("".join(ch if ch.isprintable() else " " for ch in value).split())
    return text[:max_len] or None


def parse_open_library_doc(doc: Any) -> Book | None:
    """Map one Open Library search ``doc`` to a Book, or None if unusable."""
    if not isinstance(doc, dict):
        return None

    key = _clean_text(doc.get("key"), 100)
    title = _clean_text(doc.get("title"), MAX_TITLE)
    if not key or not title:
        return None

    authors = doc.get("author_name")
    if isinstance(authors, list):
        names = [n for n in (_clean_text(a, MAX_AUTHOR) for a in authors) if n]
        author = ", ".join(names)[:MAX_AUTHOR] or "Unknown"
    else:
        author = "Unknown"

    year = doc.get("first_publish_year")
    max_year = dt.date.today().year + 1
    if not (isinstance(year, int) and not isinstance(year, bool) and MIN_YEAR <= year <= max_year):
        year = None

    return Book(source_key=key, title=title, author=author, publication_year=year)
