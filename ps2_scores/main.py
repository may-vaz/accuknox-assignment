"""Task 2: fetch student scores from an API, compute averages, draw a bar chart.

Usage:
    python -m mock_api.server &                       # serves the assumed API on :8765
    python -m ps2_scores.main --base-url http://127.0.0.1:8765 --out data/scores.png
"""

from __future__ import annotations

import argparse
import logging
import sys

from common.http import ApiError, build_session
from common.logging_utils import setup_logging
from ps2_scores.analysis import summarise
from ps2_scores.chart import plot_student_averages
from ps2_scores.client import fetch_scores

log = logging.getLogger("ps2_scores")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--base-url", default="http://127.0.0.1:8765")
    p.add_argument("--out", default="data/student_scores.png")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args(argv)
    setup_logging(args.verbose)

    try:
        records, rejected = fetch_scores(build_session(), args.base_url)
    except ApiError as exc:
        log.error("Could not load scores: %s", exc)
        return 2

    s = summarise(records)
    print(f"Records used: {len(records)} (rejected: {rejected})")
    print(f"Class average: {s.overall_average:.2f}  median: {s.median:.2f}  std dev: {s.stdev:.2f}")
    print("Per subject:  " + ", ".join(f"{k} {v:.1f}" for k, v in s.subject_averages.items()))
    print("\nStudent averages (best first):")
    for st in s.students:
        print(f"  {st.name:<12} {st.average:6.2f}  ({st.subjects} subjects)")

    path = plot_student_averages(s, args.out, "Average score per student")
    print(f"\nChart written to {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
