"""Client for the student-scores API.

Assumed contract (documented in the README, served by ``mock_api``):

    GET /students/scores ->
    {"class": "AI-101", "scores": [
        {"student_id": "S001", "name": "Asha", "subject": "Math", "score": 82.5}, ...]}
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

import requests

from common.http import ApiError, get_json

log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ScoreRecord:
    student_id: str
    name: str
    subject: str
    score: float


def _parse(item: object) -> ScoreRecord | None:
    if not isinstance(item, dict):
        return None
    sid, name, subject, score = (item.get(k) for k in ("student_id", "name", "subject", "score"))
    if not all(isinstance(v, str) and v.strip() for v in (sid, name, subject)):
        return None
    # bool is a subclass of int in Python: exclude it explicitly
    if isinstance(score, bool) or not isinstance(score, (int, float)):
        return None
    score = float(score)
    if not math.isfinite(score) or not 0 <= score <= 100:
        return None
    return ScoreRecord(sid.strip()[:32], " ".join(name.split())[:100], subject.strip()[:50], score)


def fetch_scores(session: requests.Session, base_url: str) -> tuple[list[ScoreRecord], int]:
    payload = get_json(session, f"{base_url.rstrip('/')}/students/scores")
    if not isinstance(payload, dict) or not isinstance(payload.get("scores"), list):
        raise ApiError("Unexpected response shape: missing 'scores' list")

    records, rejected = [], 0
    for item in payload["scores"]:
        rec = _parse(item)
        if rec is None:
            rejected += 1
        else:
            records.append(rec)
    if rejected:
        log.warning("Rejected %d invalid score record(s)", rejected)
    if not records:
        raise ApiError("API returned no valid score records")
    return records, rejected
