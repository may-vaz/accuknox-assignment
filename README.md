# AccuKnox AI Security Engineer — Problem Statement 1

Author: **Maeve Vas**

This repository covers the three Problem Statement 1 tasks. They share one hardened HTTP layer, one SQLite layer and one test suite.

| Task | Package | What it does |
| --- | --- | --- |
| 1. API data retrieval and storage | `ps1_books/` | Fetches books (title, author, publication year) from the Open Library Search API, upserts them into SQLite and prints a table. |
| 2. Data processing and visualisation | `ps2_scores/` | Fetches student scores from an API, computes class, student and subject averages, and saves a bar chart. |
| 3. CSV import to a database | `ps3_csv_import/` | Streams a users CSV (name, email), validates and de-duplicates it, and upserts it into SQLite, writing a rejects report. |
| Offline API | `mock_api/` | Standard-library mock of both APIs, so everything runs and tests without internet access. |

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q                       # 15 tests: unit plus integration against the mock API

# Task 1 against the live Open Library API
python -m ps1_books.main --query "computer security" --limit 25

# Tasks 1 and 2 offline
python -m mock_api.server --port 8765 &
python -m ps1_books.main --base-url http://127.0.0.1:8765 --query "*"
python -m ps2_scores.main --base-url http://127.0.0.1:8765 --out data/student_scores.png

# Task 3
python -m ps3_csv_import.main data/users_sample.csv --db data/users.db
python -m ps3_csv_import.main data/users_sample.csv --dry-run   # validate only, write nothing
```

## Assumptions

1. **Books API:** the public [Open Library Search API](https://openlibrary.org/dev/docs/api/search). It needs no key and returns `title`, `author_name` and `first_publish_year`. Only those fields are requested (`fields=` parameter).
2. **Scores API:** no public API exists, so the contract below is assumed and served by `mock_api`. Pointing `--base-url` at a real service needs no code change.
   ```json
   {"class": "AI-101", "scores": [{"student_id": "S001", "name": "Asha", "subject": "Math", "score": 88}]}
   ```
3. **Average:** the class average is the mean of every valid score. The chart shows each student's mean across subjects, with the class average as a reference line.
4. **Users CSV:** has a header row with at least `name` and `email`. Extra columns are ignored. Emails are unique per user, case-insensitively.

## Design decisions

**Untrusted input everywhere.** API responses and CSV rows cross a trust boundary, so they get the same handling a prompt firewall gives LLM input:

- HTTP: connect and read timeouts, bounded retries with exponential backoff (GET only; 429 and 5xx; honours `Retry-After`), a 5 MiB response cap, and a content-type check before JSON parsing (`common/http.py`).
- Validation: every field is type-checked and length-limited, and control characters are stripped. A string `"1999"` or a boolean is not coerced into a year. A score of 140 or `"ninety"` is rejected, not clipped. Bad records are counted and skipped, so they never crash the run.
- SQL: only `?` placeholders are used. `ORDER BY` cannot be parameterised, so it comes from an allow-list. `LIKE` wildcards in user filters are escaped. Tests prove that a `'; DROP TABLE` payload is stored as plain data.
- CSV formula injection: names starting with `= + - @` are rejected, because they would execute if the data were ever exported back to a spreadsheet.

**Data integrity.**

- Upserts on natural keys (`source_key`, `email`) make every job idempotent. Re-running never creates duplicates.
- `CHECK` and `UNIQUE` constraints in the schema back up the application checks (defence in depth).
- The CSV import runs in one transaction: all or nothing. `--dry-run` validates and then rolls back.
- A versioned migration runner (`PRAGMA user_version`) lets the schema evolve without data loss.
- SQLite runs with WAL, `foreign_keys=ON` and `busy_timeout`.

**Privacy (relevant to AI DLP).** Email addresses are PII. They are normalised, never logged in clear (`mask_email`), and the rejects report holds only line numbers and reasons, so it can be shared with the data owner without leaking personal data.

**Scale.** The CSV importer streams rows and writes in batches of 1,000, so memory stays flat for any file size. A 200 MB file-size guard bounds the work.

**Supply chain.** Two runtime dependencies (`requests`, `matplotlib`). CI runs the tests on Python 3.11 to 3.13, `bandit` (static security scan, currently clean) and `pip-audit` (known-CVE check), using a read-only workflow token.

## Project layout

```
common/            http.py (hardened client), db.py (SQLite + migrations), logging_utils.py (PII masking)
ps1_books/         models.py · client.py · repository.py · main.py
ps2_scores/        client.py · analysis.py (pure functions) · chart.py · main.py
ps3_csv_import/    validation.py · importer.py · main.py
mock_api/          server.py + fixtures (including deliberately malformed records)
tests/             pytest suite
data/              users_sample.csv (good, bad and duplicate rows)
```

## What I would add for production

- Swap SQLite for Postgres when there are several writers. The repository layer is the only code that would change.
- Structured JSON logs and OpenTelemetry traces around each external call.
- Schedule the fetch jobs with incremental sync (store `updated_at` and the last cursor) instead of full refreshes.
- Encrypt PII at rest (SQLCipher or column-level encryption), and add a retention policy for the users table.
