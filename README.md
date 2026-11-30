# AccuKnox Assignment: Problem Statement 1

By Maeve Vas
**Full written answers (all 3 problem statements):** [Maeve-AccuKnox-Assignment.pdf](Maeve-AccuKnox-Assignment.pdf)

This repository has the code for the three tasks in Problem Statement 1.

| Task | Folder | What it does |
| --- | --- | --- |
| 1. API data retrieval and storage | `ps1_books` | Gets books from a REST API, saves them in a SQLite database and prints them as a table |
| 2. Data processing and visualization | `ps2_scores` | Gets student scores from an API, works out the averages and draws a bar chart |
| 3. CSV data import | `ps3_csv_import` | Reads users (name and email) from a CSV file and saves them in a SQLite database |

## How to run it

You need Python 3.11 or newer. SQLite comes with Python, so there is nothing else to install.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Run the tests:

```bash
python -m pytest -q
```

Run each task:

```bash
# Task 1 (uses the real Open Library API)
python -m ps1_books.main --query "computer security" --limit 10

# Task 2 (start the practice API first)
python -m mock_api.server &
python -m ps2_scores.main

# Task 3
python -m ps3_csv_import.main data/users_sample.csv
```

## How the folders connect

```mermaid
flowchart LR
    subgraph Tasks
        T1[ps1_books]
        T2[ps2_scores]
        T3[ps3_csv_import]
    end
    subgraph common
        H[http.py]
        D[db.py]
    end
    T1 --> H
    T1 --> D
    T2 --> H
    T3 --> D
    H --> OL[Open Library API]
    H --> M[mock_api]
    D --> DB[(SQLite files in data)]
```

## What each folder is for

| Folder | Purpose |
| --- | --- |
| `ps1_books` | Task 1 |
| `ps2_scores` | Task 2 |
| `ps3_csv_import` | Task 3 |
| `common` | Code all three tasks share: safe API calls (`http.py`), database setup (`db.py`) and hiding emails in logs (`logging_utils.py`). Written once so it is not copied three times |
| `mock_api` | A small practice API that runs on your own laptop. Task 2 needs it because no public student scores API exists. The tests also use it so they work without internet |
| `data` | The sample CSV for Task 3. The databases (`books.db`, `users.db`) and the chart are also created here when you run the code |
| `tests` | Automatic checks that the code works, including the security checks |

## Task 1: Books

```mermaid
flowchart LR
    A[Open Library API] --> B[Check each book]
    B -- valid --> C[(books.db)]
    B -- invalid --> D[Skipped and counted]
    C --> E[Table in the terminal]
```

* The API is [Open Library](https://openlibrary.org/dev/docs/api/search). It is free and needs no key.
* Each book is checked before it is saved. A book with no title is skipped. A year that is text instead of a number is not used.
* Each book has a unique ID from the API, so running the script twice does not create duplicates. Existing rows are updated instead (this is called an upsert).

## Task 2: Student scores

```mermaid
flowchart LR
    A[Scores API] --> B[Check each score]
    B -- valid --> C[Work out averages]
    B -- invalid --> D[Rejected and counted]
    C --> E[Bar chart saved as PNG]
```

* No public scores API exists, so I made one in `mock_api`. The client code works the same with a real API. Only the URL changes.
* Scores must be numbers from 0 to 100. A score of 140 or the word "ninety" is rejected, not fixed.
* The script prints the class average, the average per subject and the average per student.
* The chart shows one bar per student with a dashed line for the class average. Students below the average are grey.

The data the practice API returns looks like this:

```json
{"class": "AI-101", "scores": [{"student_id": "S001", "name": "Asha", "subject": "Math", "score": 88}]}
```

## Task 3: CSV import

```mermaid
flowchart LR
    A[users.csv] --> B[Check each row]
    B -- valid --> C{Email seen already?}
    C -- no --> D[(users.db)]
    C -- yes --> E[Skipped as duplicate]
    B -- invalid --> F[rejects.csv with line number and reason]
```

* Emails are changed to lower case so `ROHAN@Example.com` and `rohan@example.com` count as the same person.
* Bad rows are not thrown away silently. They go to a rejects file with the line number and the reason.
* Everything is saved in one go. If something fails halfway, nothing is saved (a transaction).
* Use `--dry-run` to check a file without saving anything.

## Security

The data from an API or a CSV file comes from outside the program, so the code treats it as untrusted.

| Risk | What the code does |
| --- | --- |
| SQL injection | Values are always passed with `?` placeholders, never joined into the SQL text. A test proves a `DROP TABLE` attack is saved as plain text |
| Bad or harmful data | Every field is checked for type and length. Hidden control characters are removed |
| A slow or broken API | Every request has a timeout and a limited number of retries. Very large responses are refused |
| Spreadsheet formula attack | Names starting with `=`, `+`, `-` or `@` are rejected. They could run as formulas if the data were opened in Excel later |
| Personal data in logs | Emails are hidden in logs (`m***s@example.com`). The rejects file has only line numbers and reasons, no emails |

## Assumptions

1. The books API is Open Library.
2. The scores API follows the format shown above.
3. The class average is the average of every valid score.
4. The CSV has a header row with `name` and `email` columns.
5. All sample data in this repository is made up. No data was provided with the assignment.

## What I would add for a real product

* Use PostgreSQL instead of SQLite if many users write at the same time.
* Encrypt the personal data stored in the database.
* Run the fetch jobs on a schedule and only fetch what changed.
