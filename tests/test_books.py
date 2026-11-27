import pytest

from common.db import connect
from common.http import ApiError, build_session
from mock_api.server import start_in_thread
from ps1_books.client import fetch_books
from ps1_books.models import parse_open_library_doc
from ps1_books.repository import init_schema, list_books, upsert_books


@pytest.fixture(scope="module")
def api():
    server, url = start_in_thread()
    yield url
    server.shutdown()


def test_parse_rejects_and_cleans():
    assert parse_open_library_doc({"key": "/w/1"}) is None                     # no title
    assert parse_open_library_doc("not a dict") is None
    b = parse_open_library_doc({"key": "/w/2", "title": "  A\x07  B ", "first_publish_year": "1999"})
    assert b.title == "A B"            # control char -> space, whitespace collapsed
    assert b.publication_year is None  # string year rejected, not coerced
    assert b.author == "Unknown"
    assert parse_open_library_doc({"key": "/w/3", "title": "T", "first_publish_year": True}).publication_year is None


def test_fetch_store_display_is_idempotent(api, tmp_path):
    result = fetch_books(build_session(), "*", limit=50, base_url=api)
    assert len(result.books) == 10      # 12 docs - 1 missing title - 1 duplicate key
    assert result.skipped == 1

    conn = connect(tmp_path / "books.db")
    init_schema(conn)
    upsert_books(conn, result.books)
    upsert_books(conn, result.books)    # second run must not duplicate rows
    assert conn.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 10

    rows = list_books(conn, order_by="year")
    assert rows[0]["title"] == "The Art of Computer Programming"   # 1968, oldest first
    assert rows[-1]["publication_year"] is None                     # unknown years last


def test_author_filter_treats_wildcards_literally(api, tmp_path):
    conn = connect(tmp_path / "b.db")
    init_schema(conn)
    upsert_books(conn, fetch_books(build_session(), "*", 50, api).books)
    assert [r["author"] for r in list_books(conn, author_contains="Liz")] == ["Liz Rice"]
    assert list_books(conn, author_contains="%") == []   # '%' is not a wildcard here


def test_bad_order_by_is_rejected(tmp_path):
    conn = connect(tmp_path / "c.db")
    init_schema(conn)
    with pytest.raises(ValueError):
        list_books(conn, order_by="title; DROP TABLE books")


def test_unreachable_api_raises_clean_error():
    with pytest.raises(ApiError):
        fetch_books(build_session(total_retries=0), "x", 5, base_url="http://127.0.0.1:9")
