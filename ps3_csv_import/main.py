"""Task 3: import users from a CSV file into SQLite.

Usage:
    python -m ps3_csv_import.main data/users_sample.csv --db data/users.db
    python -m ps3_csv_import.main data/users_sample.csv --dry-run   # validate only
"""

from __future__ import annotations

import argparse
import logging
import sys

from common.db import connect
from common.logging_utils import mask_email, setup_logging
from ps3_csv_import.importer import import_users, init_schema

log = logging.getLogger("ps3_csv_import")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("csv_path")
    p.add_argument("--db", default="data/users.db")
    p.add_argument("--dry-run", action="store_true", help="validate and roll back; write nothing")
    p.add_argument("--show", type=int, default=10, help="print the first N stored users (emails masked)")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    setup_logging(args.verbose)

    conn = connect(args.db)
    init_schema(conn)
    try:
        r = import_users(conn, args.csv_path, dry_run=args.dry_run)
    except (OSError, ValueError) as exc:
        log.error("Import failed: %s", exc)
        return 2

    print(f"Rows read:            {r.rows_read}")
    print(f"Inserted / updated:   {r.inserted_or_updated}{' (dry run, rolled back)' if args.dry_run else ''}")
    print(f"Duplicates in file:   {r.duplicates_in_file}")
    print(f"Rejected:             {r.rejected}" + (f"  -> {r.rejects_path}" if r.rejects_path else ""))

    total = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    print(f"\nUsers in database: {total}")
    for row in conn.execute("SELECT name, email FROM users ORDER BY id LIMIT ?", (args.show,)):
        print(f"  {row['name']:<24} {mask_email(row['email'])}")
    return 0 if r.rejected == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
