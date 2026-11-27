"""Client for the Open Library Search API (https://openlibrary.org/dev/docs/api/search)."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import requests

from common.http import ApiError, get_json
from ps1_books.models import Book, parse_open_library_doc

log = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://openlibrary.org"
FIELDS = "key,title,author_name,first_publish_year"  # ask only for what we store
PAGE_SIZE = 100


@dataclass
class FetchResult:
    books: list[Book] = field(default_factory=list)
    skipped: int = 0


def fetch_books(
    session: requests.Session,
    query: str,
    limit: int = 50,
    base_url: str = DEFAULT_BASE_URL,
) -> FetchResult:
    """Fetch up to ``limit`` books for ``query``, following pagination."""
    if not query.strip():
        raise ValueError("query must not be empty")
    if not 1 <= limit <= 1000:
        raise ValueError("limit must be between 1 and 1000")

    result = FetchResult()
    seen: set[str] = set()
    page = 1
    url = f"{base_url.rstrip('/')}/search.json"

    while len(result.books) < limit:
        payload = get_json(
            session,
            url,
            params={"q": query, "fields": FIELDS, "limit": min(PAGE_SIZE, limit), "page": page},
        )
        if not isinstance(payload, dict) or not isinstance(payload.get("docs"), list):
            raise ApiError("Unexpected response shape: missing 'docs' list")

        docs = payload["docs"]
        for doc in docs:
            book = parse_open_library_doc(doc)
            if book is None:
                result.skipped += 1
                continue
            if book.source_key in seen:
                continue
            seen.add(book.source_key)
            result.books.append(book)
            if len(result.books) >= limit:
                break

        num_found = payload.get("numFound") if isinstance(payload.get("numFound"), int) else 0
        if not docs or page * PAGE_SIZE >= num_found:
            break
        page += 1

    log.info("Fetched %d books (%d records skipped as invalid)", len(result.books), result.skipped)
    return result
