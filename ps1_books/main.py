"""Task 1: fetch books from a REST API, store them in SQLite, display them.

Usage:
    python -m ps1_books.main --query "security engineering" --limit 25
    python -m ps1_books.main --base-url http://127.0.0.1:8765   # offline, against the mock API
"""

from __future__ import annotations

import argparse
import logging
import shutil
import sys
import textwrap

from common.db import connect
from common.http import ApiError, build_session
from common.logging_utils import setup_logging
from ps1_books.client import DEFAULT_BASE_URL, fetch_books
from ps1_books.repository import init_schema, list_books, upsert_books

log = logging.getLogger("ps1_books")


def render_table(rows) -> str:
    width = max(shutil.get_terminal_size((100, 20)).columns, 80)
    year_w, author_w = 6, 28
    title_w = width - year_w - author_w - 6
    header = f"{'Year':<{year_w}}  {'Author':<{author_w}}  {'Title':<{title_w}}"
    lines = [header, "-" * len(header)]
    for r in rows:
        year = str(r["publication_year"]) if r["publication_year"] else "—"
        author = textwrap.shorten(r["author"], author_w, placeholder="…")
        title = textwrap.shorten(r["title"], title_w, placeholder="…")
        lines.append(f"{year:<{year_w}}  {author:<{author_w}}  {title:<{title_w}}")
    lines.append(f"\n{len(rows)} book(s)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--query", default="artificial intelligence security")
    p.add_argument("--limit", type=int, default=25)
    p.add_argument("--db", default="data/books.db")
    p.add_argument("--base-url", default=DEFAULT_BASE_URL)
    p.add_argument("--order-by", choices=["year", "title", "author"], default="year")
    p.add_argument("--author", help="only display books whose author contains this text")
    p.add_argument("--skip-fetch", action="store_true", help="display what is already stored")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)

    setup_logging(args.verbose)
    conn = connect(args.db)
    init_schema(conn)

    if not args.skip_fetch:
        try:
            result = fetch_books(build_session(), args.query, args.limit, args.base_url)
        except (ApiError, ValueError) as exc:
            log.error("Fetch failed: %s", exc)
            return 2
        stored = upsert_books(conn, result.books)
        log.info("Stored %d books in %s", stored, args.db)

    print(render_table(list_books(conn, args.author, args.order_by, args.limit)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
