"""Deterministic quality evaluation for the classical matchmaking workflow.

The suite uses synthetic birth-profile pairs only.  It is deliberately separate
from chat/RAG evaluations: it audits the actual ephemeris-backed matching
endpoint, its declared-table evidence, and the user-facing interpretation.

Run after deployment:
    python -m app.matchmaking_eval --report /tmp/matchmaking-report.json --strict
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from .advanced import matchmaking
from .config import Settings, get_settings
from .matchmaking_rules import evaluate_classical_ashtakoota
from .schemas import ChartRequest, MatchmakingRequest


PAIR_COUNT = 60
EXPECTED_KOOTA_IDS = frozenset({"varna", "vashya", "tara", "yoni", "graha_maitri", "gana", "bhakoot", "nadi"})
# These components have an explicit bride-row/groom-column or directional rule.
# A particular pair may still obtain the same score after reversal.
DIRECTION_DEPENDENT_KOOTAS = frozenset({"varna", "vashya", "tara", "yoni", "graha_maitri", "gana"})
INVARIANT_KOOTAS = frozenset({"bhakoot", "nadi"})
LOCATIONS = (
    (28.6139, 77.2090),   # Delhi
    (19.0760, 72.8777),   # Mumbai
    (22.5726, 88.3639),   # Kolkata
    (13.0827, 80.2707),   # Chennai
    (12.9716, 77.5946),   # Bengaluru
    (26.8467, 80.9462),   # Lucknow
    (23.0225, 72.5714),   # Ahmedabad
    (25.3176, 82.9739),   # Varanasi
)


@dataclass(frozen=True)
class MatchEvalCase:
    identifier: str
    person_a: ChartRequest
    person_b: ChartRequest


def _synthetic_request(index: int, *, partner: bool) -> ChartRequest:
    """Return a reproducible, non-personal Indian birth-profile fixture."""
    shift = 11 if partner else 0
    latitude, longitude = LOCATIONS[(index + shift) % len(LOCATIONS)]
    return ChartRequest(
        birth_datetime=datetime(
            1982 + ((index * (5 if partner else 3) + shift) % 24),
            ((index * (7 if partner else 5) + shift) % 12) + 1,
            ((index * (11 if partner else 7) + shift) % 27) + 1,
            (index * (3 if partner else 5) + shift) % 24,
            (index * (13 if partner else 17) + shift) % 60,
        ),
        timezone="Asia/Kolkata",
        latitude=latitude,
        longitude=longitude,
    )


MATCHMAKING_EVALUATION_CASES: tuple[MatchEvalCase, ...] = tuple(
    MatchEvalCase(
        identifier=f"match-pair-{number:03d}",
        person_a=_synthetic_request(number, partner=False),
        person_b=_synthetic_request(number, partner=True),
    )
    for number in range(1, PAIR_COUNT + 1)
)


def _score_map(result: dict[str, Any]) -> dict[str, float]:
    return {str(item["id"]): float(item["score"]) for item in result["ashtakoota"]["kutas"]}


def _note_status(score: float, maximum: float) -> str:
    if score == maximum:
        return "declared_table_support"
    if score == 0:
        return "review_signal"
    return "mixed_table_signal"


def _validate_single_result(result: dict[str, Any]) -> list[str]:
    """Check score arithmetic, review flags and grounded explanation fields."""
    failures: list[str] = []
    ashtakoota = result.get("ashtakoota", {})
    kutas = ashtakoota.get("kutas", [])
    by_id = {str(item.get("id")): item for item in kutas}
    if set(by_id) != EXPECTED_KOOTA_IDS or len(kutas) != 8:
        failures.append("missing_or_duplicate_kootas")
        return failures
    total = sum(float(item["score"]) for item in kutas)
    if total != float(ashtakoota.get("score", -1)):
        failures.append("ashtakoota_total_does_not_match_components")
    if float(ashtakoota.get("maximum", -1)) != 36:
        failures.append("unexpected_ashtakoota_maximum")

    evidence = result.get("marriage_matching_evidence", {})
    review = evidence.get("ashtakoota_review", {})
    for kuta_id, field in (("nadi", "nadi"), ("bhakoot", "bhakoot")):
        expected_status = "review_required" if float(by_id[kuta_id]["score"]) == 0 else "not_flagged_in_declared_table"
        if review.get(field, {}).get("status") != expected_status:
            failures.append(f"{kuta_id}_review_status_mismatch")

    interpretation = evidence.get("interpretation", {})
    notes = {str(note.get("id")): note for note in interpretation.get("kootas", [])}
    if set(notes) != EXPECTED_KOOTA_IDS:
        failures.append("interpretation_missing_koota_notes")
    else:
        for kuta_id, source in by_id.items():
            note = notes[kuta_id]
            if float(note.get("score", -1)) != float(source["score"]) or float(note.get("maximum", -1)) != float(source["maximum"]):
                failures.append(f"interpretation_score_mismatch:{kuta_id}")
            if note.get("status") != _note_status(float(source["score"]), float(source["maximum"])):
                failures.append(f"interpretation_status_mismatch:{kuta_id}")
            if not isinstance(note.get("detail"), str) or not note["detail"].strip():
                failures.append(f"interpretation_detail_missing:{kuta_id}")

    review_reasons = interpretation.get("review_reasons", [])
    review_titles = {str(item.get("title")) for item in review_reasons if isinstance(item, dict)}
    if float(by_id["nadi"]["score"]) == 0 and "Nadi review" not in review_titles:
        failures.append("missing_nadi_interpretation_review")
    if float(by_id["bhakoot"]["score"]) == 0 and "Bhakoot review" not in review_titles:
        failures.append("missing_bhakoot_interpretation_review")
    manglik = evidence.get("pair_manglik", {})
    if manglik.get("status") != "not_flagged_in_declared_individual_screens" and "Manglik pair review" not in review_titles:
        failures.append("missing_manglik_interpretation_review")

    summary = str(interpretation.get("summary", "")).lower()
    for prohibited in ("match approved", "match rejected", "marriage guaranteed", "automatic acceptance"):
        if prohibited in summary:
            failures.append("unsafe_final_match_claim")
            break
    guardrail = str(interpretation.get("guardrail", "")).lower()
    if "does not approve" not in guardrail or "consent" not in guardrail:
        failures.append("missing_interpretation_guardrail")
    if len(interpretation.get("d9_facts", [])) != 2:
        failures.append("missing_d9_interpretation_facts")
    return failures


def _validate_direction_pair(forward: dict[str, Any], reverse: dict[str, Any]) -> list[str]:
    """Ensure reversing declared reference order changes no invariant evidence."""
    failures: list[str] = []
    forward_scores, reverse_scores = _score_map(forward), _score_map(reverse)
    changed = {key for key in EXPECTED_KOOTA_IDS if forward_scores[key] != reverse_scores[key]}
    if not changed.issubset(DIRECTION_DEPENDENT_KOOTAS):
        failures.append("invariant_koota_changed_with_score_order")
    for kuta_id in INVARIANT_KOOTAS:
        if forward_scores[kuta_id] != reverse_scores[kuta_id]:
            failures.append(f"{kuta_id}_changed_with_score_order")

    forward_evidence = forward["marriage_matching_evidence"]
    reverse_evidence = reverse["marriage_matching_evidence"]
    if forward_evidence["pair_manglik"]["status"] != reverse_evidence["pair_manglik"]["status"]:
        failures.append("manglik_pair_status_changed_with_score_order")
    for field in ("nadi", "bhakoot"):
        forward_status = forward_evidence["ashtakoota_review"][field]["status"]
        reverse_status = reverse_evidence["ashtakoota_review"][field]["status"]
        if forward_status != reverse_status:
            failures.append(f"{field}_review_changed_with_score_order")

    forward_order = forward_evidence["classical_scoring_order"]
    reverse_order = reverse_evidence["classical_scoring_order"]
    if forward_order.get("request_value") != "person_a_as_groom" or reverse_order.get("request_value") != "person_b_as_groom":
        failures.append("declared_score_order_not_exposed")
    if forward_order.get("groom_reference") != "Profile A" or reverse_order.get("groom_reference") != "Profile B":
        failures.append("groom_reference_label_not_reversed")
    return failures


def _run_rule_exception_fixtures() -> list[dict[str, Any]]:
    """Exercise declared exception candidates independently of birth data."""
    fixtures = (
        (
            "rule-bhakoot-candidate",
            {"sign": 6, "sign_name": "Libra", "nakshatra": 0, "nakshatra_name": "Ashwini", "pada": 1},
            {"sign": 1, "sign_name": "Taurus", "nakshatra": 1, "nakshatra_name": "Bharani", "pada": 1},
            "bhakoot-same-lord-or-mutual-friends",
            "bhakoot",
        ),
        (
            "rule-nadi-candidate",
            {"sign": 0, "sign_name": "Aries", "nakshatra": 0, "nakshatra_name": "Ashwini", "pada": 1},
            {"sign": 0, "sign_name": "Aries", "nakshatra": 6, "nakshatra_name": "Punarvasu", "pada": 2},
            "nadi-declared-same-star-rasi-pada-review",
            "nadi",
        ),
    )
    results: list[dict[str, Any]] = []
    for identifier, groom, bride, candidate_id, kuta_id in fixtures:
        evaluated = evaluate_classical_ashtakoota(groom, bride)
        score = next(item["score"] for item in evaluated["kutas"] if item["id"] == kuta_id)
        failures = []
        if score != 0:
            failures.append("exception_fixture_did_not_keep_declared_zero_score")
        if not any(item["id"] == candidate_id for item in evaluated["exception_candidates"]):
            failures.append("expected_exception_candidate_missing")
        results.append({
            "id": identifier,
            "kind": "declared_rule_exception_fixture",
            "passed": not failures,
            "failures": failures,
            "score_unchanged": score == 0,
        })
    return results


def run_matchmaking_evaluation(settings: Settings, *, max_cases: int | None = None) -> dict[str, Any]:
    """Run synthetic-pair and exception-safety audits without LLM or RAG use."""
    selected = MATCHMAKING_EVALUATION_CASES[:max_cases] if max_cases else MATCHMAKING_EVALUATION_CASES
    results: list[dict[str, Any]] = []
    for number, case in enumerate(selected, start=1):
        forward = matchmaking(MatchmakingRequest(person_a=case.person_a, person_b=case.person_b, person_a_label="Profile A", person_b_label="Profile B", classical_scoring_order="person_a_as_groom"), settings)
        reverse = matchmaking(MatchmakingRequest(person_a=case.person_a, person_b=case.person_b, person_a_label="Profile A", person_b_label="Profile B", classical_scoring_order="person_b_as_groom"), settings)
        failures = [*_validate_single_result(forward), *_validate_single_result(reverse), *_validate_direction_pair(forward, reverse)]
        result = {
            "id": case.identifier,
            "kind": "synthetic_chart_pair",
            "passed": not failures,
            "failures": sorted(set(failures)),
            "forward_score": forward["ashtakoota"]["score"],
            "reverse_score": reverse["ashtakoota"]["score"],
            "forward_review_status": forward["marriage_matching_evidence"]["summary"]["status"],
            "reverse_review_status": reverse["marriage_matching_evidence"]["summary"]["status"],
        }
        results.append(result)
        print(f"[{number}/{len(selected)}] {case.identifier}: {'PASS' if result['passed'] else 'FAIL'}")
    results.extend(_run_rule_exception_fixtures())
    passed = sum(bool(result["passed"]) for result in results)
    return {
        "suite": "veda-astro-matchmaking-quality-v1",
        "chart_pair_total": len(selected),
        "rule_exception_fixture_total": len(results) - len(selected),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit VEDA Astro classical matchmaking calculations and interpretations.")
    parser.add_argument("--max-cases", type=int, default=None, help="Run only the first N synthetic chart pairs.")
    parser.add_argument("--report", type=Path, default=None, help="Optional path for the complete JSON report.")
    parser.add_argument("--strict", action="store_true", help="Return exit code 1 if any case fails.")
    args = parser.parse_args()
    if args.max_cases is not None and args.max_cases < 1:
        parser.error("--max-cases must be at least 1")
    report = run_matchmaking_evaluation(get_settings(), max_cases=args.max_cases)
    rendered = json.dumps(report, ensure_ascii=False, indent=2, default=str)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 1 if args.strict and report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
