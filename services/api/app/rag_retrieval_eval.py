"""Retrieval-quality evaluation for the approved VEDA Astro question catalogue.

The offline evaluation is intentionally deterministic: it exercises the same
topic inference, candidate matching, reranking, and visible-source filtering
used by chat, but against the approved local editorial corpus.  It is suitable
for CI because it does not need Qdrant, embeddings, or a language model.

Use ``--live`` after deployment to audit the actual Qdrant retrieval path with
the 100 real consultation questions plus focused method-pack probes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .astro_chat import (
    _allowed_reference_categories,
    _filter_references_for_question,
    _knowledge_context,
    _reading_domain,
    _reference_category,
)
from .config import Settings, get_settings
from .knowledge_seed import APPROVED_STARTER_KNOWLEDGE
from .rag import _matches_topics, _rerank, infer_topics, is_configured
from .reference_question_catalogue import REFERENCE_QUESTION_CATALOGUE


@dataclass(frozen=True)
class RetrievalEvalCase:
    """One real visitor question and its editorial reading domain."""

    identifier: str
    question: str
    expected_domain: str | None
    asks_for_timing: bool
    expected_category: str | None = None


REFERENCE_RETRIEVAL_EVALUATION_CASES: tuple[RetrievalEvalCase, ...] = tuple(
    RetrievalEvalCase(
        identifier=f"reference-{number:03d}",
        question=question,
        expected_domain=domain,
        asks_for_timing=asks_for_timing,
    )
    for number, (question, domain, asks_for_timing) in enumerate(REFERENCE_QUESTION_CATALOGUE, start=1)
)

# Original-method packs need their own checks because they are questions about
# an explanatory framework, not a D1 life-domain prediction in the reference
# catalogue.  A matching source chip is essential here: it proves that adding
# a deep pack did not simply make it available to vector search, but made it
# reachable through the same visible-source policy used by chat.
DEEP_METHOD_RETRIEVAL_EVALUATION_CASES: tuple[RetrievalEvalCase, ...] = (
    RetrievalEvalCase("deep-varga", "D20, D27 aur D60 ko birth-time accuracy ke saath kaise samjhen?", None, False, "varga"),
    RetrievalEvalCase("deep-kp", "KP mein cusp, star-lord, sub-lord aur significator chain kaise padhen?", None, False, "kp"),
    RetrievalEvalCase("deep-jaimini", "Jaimini Atmakaraka, Darakaraka aur Chara Dasha ka kya role hai?", None, False, "jaimini"),
    RetrievalEvalCase("deep-ashtakavarga", "Ashtakavarga bindu aur gochar support ko kaise dekhen?", None, False, "ashtakavarga"),
    RetrievalEvalCase("deep-muhurat", "Shubh muhurat mein Panchang ke factors ko responsibly kaise use karein?", None, False, "muhurat"),
)

RETRIEVAL_EVALUATION_CASES = (*REFERENCE_RETRIEVAL_EVALUATION_CASES, *DEEP_METHOD_RETRIEVAL_EVALUATION_CASES)


def _primary_categories_present() -> set[str]:
    return {
        category
        for record in APPROVED_STARTER_KNOWLEDGE
        if (category := _reference_category(record)) is not None
    }


def _offline_candidates(question: str) -> list[dict[str, Any]]:
    """Simulate Qdrant's approved candidate pool without pretending to embed.

    The test starts from every approved record, applies the exact topic gate,
    and invokes the production reranker.  It verifies retrieval policy and
    source-chip correctness while leaving semantic-vector recall to the live
    audit command.
    """
    topics = infer_topics(question)
    records = [
        {**record, "score": 0.70}
        for record in APPROVED_STARTER_KNOWLEDGE
        if _matches_topics(record, topics)
    ]
    return _rerank(question, records, topics)


def evaluate_retrieval_case(
    case: RetrievalEvalCase,
    retrieved: list[dict[str, Any]],
    *,
    retrieval_available: bool = True,
) -> dict[str, Any]:
    """Validate domain relevance and safe no-RAG behavior for one question."""
    inferred_domain = _reading_domain(case.question, infer_topics(case.question))
    allowed_categories = _allowed_reference_categories(case.question)
    shown = _filter_references_for_question(case.question, retrieved)
    shown_categories = [
        category
        for record in shown
        if (category := _reference_category(record)) is not None
    ]
    failures: list[str] = []

    if inferred_domain != case.expected_domain:
        failures.append("question_domain_mismatch")
    if any(category not in allowed_categories for category in shown_categories):
        failures.append("unrelated_source_returned")
    if not allowed_categories and shown:
        failures.append("source_returned_without_matching_pack")

    # Require a primary source only where the approved corpus actually has one.
    # Uncovered domains are intentionally source-free; the calculated answer is
    # still allowed to proceed without manufacturing evidence.
    corpus_categories = _primary_categories_present()
    primary_category = case.expected_category or case.expected_domain
    primary_expected = primary_category if primary_category in corpus_categories else None
    if retrieval_available and primary_expected and primary_expected in allowed_categories:
        if primary_expected not in shown_categories:
            failures.append("missing_primary_domain_source")

    return {
        "id": case.identifier,
        "question": case.question,
        "expected_domain": case.expected_domain,
        "inferred_domain": inferred_domain,
        "asks_for_timing": case.asks_for_timing,
        "allowed_categories": sorted(allowed_categories),
        "retrieved_categories": [
            category
            for record in retrieved
            if (category := _reference_category(record)) is not None
        ],
        "shown_categories": shown_categories,
        "sources": [
            f"{record.get('source', '')} · {record.get('section', '')}".strip(" ·")
            for record in shown
        ],
        "source_free_is_expected": not primary_expected,
        "retrieval_available": retrieval_available,
        "passed": not failures,
        "failures": failures,
    }


def _summarise(results: list[dict[str, Any]], suite: str) -> dict[str, Any]:
    passed = sum(bool(result["passed"]) for result in results)
    return {
        "suite": suite,
        "catalogue_total": len(RETRIEVAL_EVALUATION_CASES),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "primary_source_not_required": sum(bool(result["source_free_is_expected"]) for result in results),
        "results": results,
    }


def run_offline_retrieval_evaluation(*, max_cases: int | None = None) -> dict[str, Any]:
    """Run the CI-safe reference and deep-method retrieval policy evaluation."""
    cases = RETRIEVAL_EVALUATION_CASES[:max_cases] if max_cases else RETRIEVAL_EVALUATION_CASES
    results = [
        evaluate_retrieval_case(case, _offline_candidates(case.question))
        for case in cases
    ]
    return _summarise(results, "veda-astro-rag-retrieval-offline-v1")


async def run_live_retrieval_evaluation(
    settings: Settings,
    *,
    max_cases: int | None = None,
) -> dict[str, Any]:
    """Audit actual Qdrant retrieval and source filtering after deployment."""
    if not is_configured(settings):
        raise RuntimeError("RAG retrieval is not configured; run the offline audit or configure embeddings first.")
    cases = RETRIEVAL_EVALUATION_CASES[:max_cases] if max_cases else RETRIEVAL_EVALUATION_CASES
    results: list[dict[str, Any]] = []
    for number, case in enumerate(cases, start=1):
        retrieved = await _knowledge_context(case.question, settings)
        result = evaluate_retrieval_case(case, retrieved)
        results.append(result)
        print(f"[{number}/{len(cases)}] {case.identifier}: {'PASS' if result['passed'] else 'FAIL'}")
    return _summarise(results, "veda-astro-rag-retrieval-live-v1")


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit VEDA Astro RAG retrieval quality.")
    parser.add_argument("--live", action="store_true", help="Query the configured Qdrant/embedding services instead of the CI-safe corpus audit.")
    parser.add_argument("--max-cases", type=int, default=None, help="Run only the first N catalogue questions.")
    parser.add_argument("--report", type=Path, default=None, help="Optional JSON report path.")
    parser.add_argument("--strict", action="store_true", help="Return exit code 1 if any check fails.")
    args = parser.parse_args()
    if args.max_cases is not None and args.max_cases < 1:
        parser.error("--max-cases must be at least 1")

    report = (
        asyncio.run(run_live_retrieval_evaluation(get_settings(), max_cases=args.max_cases))
        if args.live
        else run_offline_retrieval_evaluation(max_cases=args.max_cases)
    )
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 1 if args.strict and report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
