"""Pure functions for score statistics (no I/O, so they are trivial to test)."""

from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass

from ps2_scores.client import ScoreRecord


@dataclass(frozen=True)
class StudentSummary:
    student_id: str
    name: str
    average: float
    subjects: int


@dataclass(frozen=True)
class ClassSummary:
    overall_average: float   # mean of all individual scores
    median: float
    stdev: float
    students: list[StudentSummary]  # sorted best first
    subject_averages: dict[str, float]


def summarise(records: list[ScoreRecord]) -> ClassSummary:
    if not records:
        raise ValueError("no records to summarise")

    by_student: dict[str, list[ScoreRecord]] = defaultdict(list)
    by_subject: dict[str, list[float]] = defaultdict(list)
    for r in records:
        by_student[r.student_id].append(r)
        by_subject[r.subject].append(r.score)

    students = sorted(
        (
            StudentSummary(
                student_id=sid,
                name=recs[0].name,
                average=statistics.fmean(x.score for x in recs),
                subjects=len(recs),
            )
            for sid, recs in by_student.items()
        ),
        key=lambda s: (-s.average, s.name),
    )
    all_scores = [r.score for r in records]
    return ClassSummary(
        overall_average=statistics.fmean(all_scores),
        median=statistics.median(all_scores),
        stdev=statistics.pstdev(all_scores),
        students=students,
        subject_averages={k: statistics.fmean(v) for k, v in sorted(by_subject.items())},
    )
