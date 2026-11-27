import csv

import pytest

from common.db import connect
from common.logging_utils import mask_email
from ps3_csv_import.importer import import_users, init_schema
from ps3_csv_import.validation import RowError, normalise_email, normalise_name


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "users.db")
    init_schema(c)
    return c


def write_csv(path, rows, header=("name", "email")):
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)
    return path


def test_validation_rules():
    assert normalise_email("  ROHAN@Example.COM ") == "rohan@example.com"
    assert normalise_name("  Zoya   Khan ") == "Zoya Khan"
    for bad in ["", "a b@example.com", "nobody@localhost", "@example.com"]:
        with pytest.raises(RowError):
            normalise_email(bad)
    with pytest.raises(RowError):
        normalise_name('=HYPERLINK("http://x")')


def test_sample_file(conn, tmp_path):
    src = tmp_path / "users.csv"
    src.write_text(open("data/users_sample.csv", encoding="utf-8").read(), encoding="utf-8")
    r = import_users(conn, src)
    assert r.rows_read == 11
    assert r.inserted_or_updated == 5
    assert r.duplicates_in_file == 1
    assert r.rejected == 5
    rejects = list(csv.DictReader(r.rejects_path.open()))
    assert {x["line"] for x in rejects} == {"5", "7", "8", "10", "11"}
    assert "@" not in r.rejects_path.read_text()   # no PII in the rejects file


def test_reimport_is_idempotent_and_updates_names(conn, tmp_path):
    f = write_csv(tmp_path / "a.csv", [("Asha", "asha@example.com")])
    import_users(conn, f)
    f2 = write_csv(tmp_path / "b.csv", [("Asha K", "ASHA@example.com")])
    import_users(conn, f2)
    rows = conn.execute("SELECT name, email FROM users").fetchall()
    assert [tuple(r) for r in rows] == [("Asha K", "asha@example.com")]


def test_dry_run_writes_nothing(conn, tmp_path):
    f = write_csv(tmp_path / "a.csv", [("Asha", "asha@example.com")])
    import_users(conn, f, dry_run=True)
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_missing_column_fails_fast(conn, tmp_path):
    f = write_csv(tmp_path / "a.csv", [("Asha",)], header=("name",))
    with pytest.raises(ValueError, match="email"):
        import_users(conn, f)


def test_sql_injection_payload_is_stored_as_data(conn, tmp_path):
    f = write_csv(tmp_path / "a.csv", [("Robert'); DROP TABLE users;--", "bobby@example.com")])
    import_users(conn, f)
    assert conn.execute("SELECT name FROM users").fetchone()[0].startswith("Robert'")


def test_mask_email():
    assert mask_email("maeve.vas@example.com") == "m***s@example.com"
    assert mask_email("ab@x.io") == "a***@x.io"
