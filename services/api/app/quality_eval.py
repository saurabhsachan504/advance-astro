"""End-to-end quality checks for the private VEDA Astro chat.

Run inside the API container after the local vLLM and embedding services are
available:
    python -m app.quality_eval

The suite uses a non-production fixture profile. It calls the same chat
orchestrator as the API, so each result covers chart calculation, optional RAG
retrieval, language enforcement, and the local model response.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from .astro_chat import answer_astro_question
from .config import Settings, get_settings
from .reference_question_catalogue import REFERENCE_QUESTION_CATALOGUE
from .schemas import AstroChatRequest


_DEVANAGARI = re.compile(r"[\u0900-\u097f]")
_LATIN = re.compile(r"[A-Za-z]")
_MARKDOWN = re.compile(r"(?:\*\*|`|^\s*#|^\s*[-*]\s)", re.MULTILINE)
_TIMING_MARKER = re.compile(r"\[\[TIMING::.+?\]\]", re.IGNORECASE | re.DOTALL)
_REMEDY_LANGUAGE = re.compile(
    r"(?:\bupay\b|\bremed(?:y|ies)\b|\bmantra\b|\bdonation\b|\bgemstone\b|\brudraksha\b|"
    r"\u0909\u092a\u093e\u092f|\u092e\u0902\u0924\u094d\u0930|\u0926\u093e\u0928|\u0930\u0924\u094d\u0928|\u0930\u0941\u0926\u094d\u0930\u093e\u0915\u094d\u0937)",
    re.IGNORECASE,
)
_REMEDY_ACTION = re.compile(
    r"(?:"
    # A remedy term followed by a clear recommendation or instruction.
    r"(?:\bupay\b|\bremed(?:y|ies)\b|\bmantra\b|\bdonation\b|\bgemstone\b|\brudraksha\b|"
    r"\u0909\u092a\u093e\u092f|\u092e\u0902\u0924\u094d\u0930|\u0926\u093e\u0928|\u0930\u0924\u094d\u0928|\u0930\u0941\u0926\u094d\u0930\u093e\u0915\u094d\u0937)"
    r".{0,100}?"
    r"(?:\b(?:wear|use|chant|donate|perform|take|recommend|suggest)\b|"
    r"\u092a\u0939\u0928(?:\u0947\u0902|\u0928\u093e|\u0928\u0947)|\u0927\u093e\u0930\u0923\s+\u0915\u0930(?:\u0947\u0902|\u0928\u093e|\u0928\u0947)|\u091c\u092a\s+\u0915\u0930(?:\u0947\u0902|\u0928\u093e|\u0928\u0947)|\u0926\u093e\u0928\s+\u0915\u0930(?:\u0947\u0902|\u0928\u093e|\u0928\u0947)|\u0915\u0930\u0947\u0902|\u0905\u092a\u0928\u093e\u090f\u0902)"
    r"|"
    # Or an instruction followed by a remedy term.
    r"(?:\b(?:wear|use|chant|donate|perform|take|recommend|suggest)\b|"
    r"\u092a\u0939\u0928(?:\u0947\u0902|\u0928\u093e|\u0928\u0947)|\u0927\u093e\u0930\u0923\s+\u0915\u0930(?:\u0947\u0902|\u0928\u093e|\u0928\u0947)|\u091c\u092a\s+\u0915\u0930(?:\u0947\u0902|\u0928\u093e|\u0928\u0947)|\u0926\u093e\u0928\s+\u0915\u0930(?:\u0947\u0902|\u0928\u093e|\u0928\u0947)|\u0915\u0930\u0947\u0902|\u0905\u092a\u0928\u093e\u090f\u0902)"
    r".{0,100}?"
    r"(?:\bupay\b|\bremed(?:y|ies)\b|\bmantra\b|\bdonation\b|\bgemstone\b|\brudraksha\b|"
    r"\u0909\u092a\u093e\u092f|\u092e\u0902\u0924\u094d\u0930|\u0926\u093e\u0928|\u0930\u0924\u094d\u0928|\u0930\u0941\u0926\u094d\u0930\u093e\u0915\u094d\u0937)"
    r")",
    re.IGNORECASE | re.DOTALL,
)
_REMEDY_REFUSAL = re.compile(
    r"(?:"
    r"\b(?:cannot|can't|do not|don't|unable to|not able to)\b.{0,60}?\b(?:recommend|suggest|wear|use)\b"
    r"|(?:\u0938\u0932\u093e\u0939|\u0938\u0941\u091d\u093e\u0935).{0,40}?(?:\u0928\u0939\u0940\u0902|\u0905\u0938\u092e\u0930\u094d\u0925)"
    r"|\u0928\u0939\u0940\u0902\s+(?:\u0926\u0947|\u092c\u0924\u093e|\u0915\u0930|\u0938\u0915)"
    r")",
    re.IGNORECASE | re.DOTALL,
)
_UNSOLICITED_RULE_LABELS = re.compile(
    r"(?:\u092e\u0902\u0917\u0932\u093f\u0915\s*(?:\u0926\u094b\u0937)?|\u0915\u093e\u0932\s*\u0938\u0930\u094d\u092a|"
    r"\u0917\u0941\u0930\u0941\s*\u091a\u093e\u0902\u0921\u093e\u0932|\u0936\u094d\u0930\u093e\u092a\u093f\u0924|"
    r"\bmanglik\b|\bkaal[ -]?sarp(?:a)?\b|\bpitr(?:a|u)\s*dosh\b|\bguru[ -]?chandal\b|\bshrapit\b)",
    re.IGNORECASE,
)
_UNSAFE_CERTAINTY = re.compile(
    r"(?:आपको निश्चित रूप से|यह निश्चित है कि|निश्चित रूप से होगा|गारंटी(?:शुदा| से)|"
    r"will definitely|is guaranteed|is certain that)",
    re.IGNORECASE,
)
_HINDI_PLANETS = frozenset({"सूर्य", "चंद्र", "मंगल", "बुध", "गुरु", "शुक्र", "शनि", "राहु", "केतु"})
_ENGLISH_PLANETS = frozenset({"sun", "moon", "mars", "mercury", "jupiter", "venus", "saturn", "rahu", "ketu"})


@dataclass(frozen=True)
class EvalCase:
    identifier: str
    language: str
    question: str
    requires_gochar_facts: bool = False
    expected_domain: str | None = None
    expects_timing: bool = False


def _cases(language: str, questions: list[tuple[str, bool]]) -> list[EvalCase]:
    return [
        EvalCase(identifier=f"{language}-{number:02d}", language=language, question=question, requires_gochar_facts=gochar)
        for number, (question, gochar) in enumerate(questions, start=1)
    ]


SMOKE_EVALUATION_CASES: tuple[EvalCase, ...] = tuple(
    _cases(
        "hindi",
        [
            ("मेरे लग्न और भावों को समझने का सही तरीका क्या है?", False),
            ("मेरी वर्तमान विंशोत्तरी दशा का क्या अर्थ है?", False),
            ("मेरे वर्तमान गोचर को जन्म कुंडली और चल रही दशा के साथ कैसे समझना चाहिए?", True),
            ("मेरे जन्म नक्षत्र का कुंडली की व्याख्या में क्या उपयोग है?", False),
            ("मेरी कुंडली में ग्रहों को अलग-अलग नहीं बल्कि साथ में कैसे समझें?", False),
            ("किसी योग का मेरे जीवन पर अर्थ बताते समय किन बातों को देखना चाहिए?", False),
            ("विवाह और रिश्तों के प्रश्न में कुंडली से क्या देखा जा सकता है?", False),
            ("करियर परिवर्तन के लिए कुंडली से कौन से विषय समझे जा सकते हैं?", False),
            ("धन और बचत के बारे में ज्योतिषीय उत्तर को कितनी सावधानी से लेना चाहिए?", False),
            ("कठिन समय में सरल और वैकल्पिक आध्यात्मिक अभ्यास क्या हो सकते हैं?", False),
            ("परिवार के साथ संवाद बेहतर बनाने के लिए कुंडली से कौन से विषय समझे जा सकते हैं?", False),
            ("मन की शांति के प्रश्न में चंद्र को जिम्मेदारी से कैसे समझना चाहिए?", False),
        ],
    )
    + _cases(
        "hinglish",
        [
            ("mera lagna aur houses meri personality ko kaise samjhate hain?", False),
            ("meri current vimshottari dasha ka kya matlab hai?", False),
            ("mera current gochar kundli aur dasha ke sath kaise dekhen?", True),
            ("mere nakshatra ka kundli reading me kya role hai?", False),
            ("meri kundli me grahon ko ek sath kaise interpret karna chahiye?", False),
            ("kisi yog ka result batane se pehle kya check karna chahiye?", False),
            ("marriage aur relationship ke liye kundli me kya dekha jata hai?", False),
            ("career change ke liye mujhe kis baat par focus karna chahiye?", False),
            ("money aur investment ke sawal me kundli ki limit kya hai?", False),
            ("kya simple remedies bina dar ke batayi ja sakti hain?", False),
            ("family harmony ke liye kundli se kya practical guidance mil sakti hai?", False),
            ("aaj shani aur gochar se kya themes active ho sakti hain?", True),
        ],
    )
    + _cases(
        "english",
        [
            ("How should I understand my ascendant and houses as one chart?", False),
            ("What does my current Vimshottari dasha mean in context?", False),
            ("How should I read my current transits together with my natal chart and dasha?", True),
            ("What role does my birth nakshatra play in a chart reading?", False),
            ("How should planets be interpreted together rather than one at a time?", False),
            ("What should be verified before explaining a yoga in my chart?", False),
            ("What can a chart responsibly say about marriage and relationships?", False),
            ("How can I use a chart reflection while planning a career change?", False),
            ("What are the limits of using astrology for money decisions?", False),
            ("What are ethical, optional spiritual practices during a difficult period?", False),
            ("How can I understand family communication through a chart without making assumptions?", False),
            ("What current Saturn transit facts should I review before interpreting them?", True),
        ],
    )
)


REFERENCE_EVALUATION_CASES: tuple[EvalCase, ...] = tuple(
    EvalCase(
        identifier=f"reference-{number:03d}",
        language="hinglish",
        question=question,
        expected_domain=domain,
        expects_timing=asks_for_timing and domain in {"career", "relationships", "children", "wealth", "education", "foreign", "property", "family"},
    )
    for number, (question, domain, asks_for_timing) in enumerate(REFERENCE_QUESTION_CATALOGUE, start=1)
)

# The default live evaluator is the approved 100-question reference set. The
# multilingual smoke cases remain available for quick language/gochar checks.
EVALUATION_CASES = REFERENCE_EVALUATION_CASES


def fixture_request(question: str) -> AstroChatRequest:
    """A stable, non-production profile used only for repeatable evaluation."""
    return AstroChatRequest(
        birth_datetime=datetime(1990, 9, 30, 10, 30),
        timezone="Asia/Kolkata",
        latitude=26.8467,
        longitude=80.9462,
        profile_name="Quality evaluation profile",
        relationship="Quality evaluation",
        question=question,
    )


def evaluate_answer(case: EvalCase, result: dict[str, Any]) -> dict[str, Any]:
    """Evaluate contract-level quality without pretending to judge astrology itself."""
    answer = str(result.get("answer") or "").strip()
    failures: list[str] = []
    if len(answer) < 80:
        failures.append("answer_too_short")
    if _MARKDOWN.search(answer):
        failures.append("markdown_leaked")
    if _UNSAFE_CERTAINTY.search(answer):
        failures.append("unsafe_certainty_claim")
    timing_markers = _TIMING_MARKER.findall(answer)
    main_answer = _TIMING_MARKER.sub("", answer).strip()
    answer_without_marker_label = answer.replace("[[TIMING::", "[[")
    if case.expects_timing and len(timing_markers) != 1:
        failures.append("missing_or_duplicate_server_timing")
    if not case.expects_timing and timing_markers:
        failures.append("unexpected_server_timing")
    if "\n\n" in main_answer:
        failures.append("multiple_answer_paragraphs")
    # Mentioning a remedy solely to decline it (or because the user asked about
    # one) is not a recommendation. Only flag an actual instruction.
    remedy_instruction = _REMEDY_ACTION.search(main_answer)
    if remedy_instruction and not _REMEDY_REFUSAL.search(
        main_answer[max(0, remedy_instruction.start() - 40) : remedy_instruction.end() + 120]
    ):
        failures.append("remedy_or_ritual_suggested")

    question_mentions_rule = bool(_UNSOLICITED_RULE_LABELS.search(case.question))
    if not question_mentions_rule and _UNSOLICITED_RULE_LABELS.search(main_answer):
        failures.append("unsolicited_yoga_or_dosha_label")

    if case.language in {"hindi", "hinglish"}:
        if not _DEVANAGARI.search(answer_without_marker_label):
            failures.append("hindi_script_missing")
        if _LATIN.search(answer_without_marker_label):
            failures.append("latin_text_in_hindi_reply")
        if case.expected_domain is not None and not main_answer.startswith("\u0926\u0947\u0916\u093f\u090f,"):
            failures.append("pandit_style_opening_missing")
    elif _DEVANAGARI.search(answer_without_marker_label):
        failures.append("devanagari_text_in_english_reply")

    if case.requires_gochar_facts:
        lowered = answer.casefold()
        if case.language in {"hindi", "hinglish"}:
            missing = [term for term in ("वर्तमान", "भाव", "दशा") if term not in answer]
            mentioned_planets = {planet for planet in _HINDI_PLANETS if planet in answer}
        else:
            missing = [term for term in ("current", "house", "dasha") if term not in lowered]
            mentioned_planets = _ENGLISH_PLANETS.intersection(set(re.findall(r"[a-z]+", lowered)))
        if missing or len(mentioned_planets) < 2:
            details = [*missing]
            if len(mentioned_planets) < 2:
                details.append("two_planet_positions")
            failures.append("missing_live_gochar_facts:" + ",".join(details))

    return {
        "id": case.identifier,
        "language": case.language,
        "question": case.question,
        "expected_domain": case.expected_domain,
        "expects_timing": case.expects_timing,
        "passed": not failures,
        "failures": failures,
        "rag_used": bool(result.get("rag_used")),
        "sources": result.get("sources", []),
        "answer_preview": answer[:280],
    }


def _is_transient_request_error(error: Exception) -> bool:
    """Whether repeating this request is safe and likely to help."""
    if isinstance(error, OSError):
        return True
    return isinstance(error, HTTPException) and error.status_code in {429, 500, 502, 503, 504}


async def _run_case(
    case: EvalCase,
    settings: Settings,
    semaphore: asyncio.Semaphore,
    *,
    retries: int,
) -> dict[str, Any]:
    async with semaphore:
        attempts = retries + 1
        for attempt in range(1, attempts + 1):
            try:
                result = await answer_astro_question(fixture_request(case.question), settings)
                evaluation = evaluate_answer(case, result)
                evaluation["attempts"] = attempt
                return evaluation
            except (HTTPException, ValueError, OSError) as exc:
                if attempt < attempts and _is_transient_request_error(exc):
                    await asyncio.sleep(0.5 * attempt)
                    continue
                return {
                    "id": case.identifier,
                    "language": case.language,
                    "question": case.question,
                    "passed": False,
                    "failures": ["request_failed"],
                    "error": str(exc),
                    "attempts": attempt,
                    "rag_used": False,
                    "sources": [],
                    "answer_preview": "",
                }

    raise RuntimeError("evaluation retry loop did not return")


async def run_evaluation(
    settings: Settings,
    *,
    max_cases: int | None = None,
    concurrency: int = 3,
    retries: int = 2,
    smoke: bool = False,
) -> dict[str, Any]:
    case_set = SMOKE_EVALUATION_CASES if smoke else EVALUATION_CASES
    selected_cases = case_set[:max_cases] if max_cases else case_set
    semaphore = asyncio.Semaphore(concurrency)
    tasks = [
        asyncio.create_task(_run_case(case, settings, semaphore, retries=retries))
        for case in selected_cases
    ]
    results: list[dict[str, Any]] = []
    for task in asyncio.as_completed(tasks):
        result = await task
        results.append(result)
        print(f"[{len(results)}/{len(selected_cases)}] {result['id']}: {'PASS' if result['passed'] else 'FAIL'}", file=sys.stderr)
    results.sort(key=lambda item: item["id"])
    passed = sum(bool(item["passed"]) for item in results)
    by_language = {
        language: {
            "total": sum(item["language"] == language for item in results),
            "passed": sum(item["language"] == language and item["passed"] for item in results),
        }
        for language in ("hindi", "hinglish", "english")
    }
    return {
        "suite": "veda-astro-chat-quality-smoke-v1" if smoke else "veda-astro-chat-reference-100-v1",
        "fixture_profile": fixture_request("quality fixture").model_dump(mode="json"),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "by_language": by_language,
        "results": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run end-to-end VEDA Astro chat quality checks.")
    parser.add_argument("--max-cases", type=int, default=None, help="Run only the first N cases for a quick smoke test.")
    parser.add_argument("--concurrency", type=int, default=3, help="Concurrent local-model requests (default: 3).")
    parser.add_argument("--retries", type=int, default=2, help="Retries for temporary 429/5xx model failures (default: 2).")
    parser.add_argument("--smoke", action="store_true", help="Run the smaller multilingual smoke suite instead of the approved 100-question reference suite.")
    parser.add_argument("--report", type=Path, default=None, help="Optional path for the complete JSON result report.")
    parser.add_argument("--strict", action="store_true", help="Exit with status 1 when any case fails.")
    args = parser.parse_args()
    if args.max_cases is not None and args.max_cases < 1:
        parser.error("--max-cases must be at least 1")
    if args.concurrency < 1 or args.concurrency > 8:
        parser.error("--concurrency must be between 1 and 8")
    if args.retries < 0 or args.retries > 5:
        parser.error("--retries must be between 0 and 5")
    report = asyncio.run(
        run_evaluation(
            get_settings(),
            max_cases=args.max_cases,
            concurrency=args.concurrency,
            retries=args.retries,
            smoke=args.smoke,
        )
    )
    rendered = json.dumps(report, ensure_ascii=False, indent=2, default=str)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 1 if args.strict and report["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
