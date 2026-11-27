import pytest

from common.http import build_session
from mock_api.server import start_in_thread
from ps2_scores.analysis import summarise
from ps2_scores.chart import plot_student_averages
from ps2_scores.client import ScoreRecord, fetch_scores


@pytest.fixture(scope="module")
def api():
    server, url = start_in_thread()
    yield url
    server.shutdown()


def test_fetch_rejects_invalid_records(api):
    records, rejected = fetch_scores(build_session(), api)
    assert len(records) == 18
    assert rejected == 3   # score 140, non-numeric score, empty id


def test_summary_maths():
    recs = [
        ScoreRecord("1", "A", "Math", 80), ScoreRecord("1", "A", "CS", 100),
        ScoreRecord("2", "B", "Math", 60),
    ]
    s = summarise(recs)
    assert s.overall_average == pytest.approx(80.0)          # mean of all scores
    assert [st.name for st in s.students] == ["A", "B"]      # best first
    assert s.students[0].average == pytest.approx(90.0)
    assert s.subject_averages == {"CS": 100.0, "Math": 70.0}


def test_chart_is_written(api, tmp_path):
    records, _ = fetch_scores(build_session(), api)
    out = plot_student_averages(summarise(records), tmp_path / "chart.png", "t")
    assert out.exists() and out.stat().st_size > 10_000
