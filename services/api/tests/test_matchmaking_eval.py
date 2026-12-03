from app.config import Settings
from app.matchmaking_eval import (
    MATCHMAKING_EVALUATION_CASES,
    PAIR_COUNT,
    run_matchmaking_evaluation,
)


def test_matchmaking_quality_suite_has_broad_synthetic_pair_coverage():
    assert PAIR_COUNT == 60
    assert len(MATCHMAKING_EVALUATION_CASES) == PAIR_COUNT
    assert len({case.identifier for case in MATCHMAKING_EVALUATION_CASES}) == PAIR_COUNT


def test_matchmaking_quality_suite_checks_scores_direction_and_interpretations(tmp_path):
    report = run_matchmaking_evaluation(Settings(ephemeris_path=tmp_path), max_cases=3)

    assert report["suite"] == "veda-astro-matchmaking-quality-v1"
    assert report["chart_pair_total"] == 3
    assert report["rule_exception_fixture_total"] == 2
    assert report["total"] == 5
    assert report["failed"] == 0
    assert all(item["passed"] for item in report["results"])
