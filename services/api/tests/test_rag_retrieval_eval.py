from app.rag_retrieval_eval import (
    DEEP_METHOD_RETRIEVAL_EVALUATION_CASES,
    REFERENCE_RETRIEVAL_EVALUATION_CASES,
    RETRIEVAL_EVALUATION_CASES,
    RetrievalEvalCase,
    evaluate_retrieval_case,
    run_offline_retrieval_evaluation,
)


def test_offline_retrieval_audit_covers_the_approved_catalogue_and_deep_method_packs():
    report = run_offline_retrieval_evaluation()

    assert len(REFERENCE_RETRIEVAL_EVALUATION_CASES) == 100
    assert len(DEEP_METHOD_RETRIEVAL_EVALUATION_CASES) == 5
    assert len(RETRIEVAL_EVALUATION_CASES) == 105
    assert report["total"] == 105
    assert report["failed"] == 0
    assert report["passed"] == 105


def test_retrieval_audit_rejects_an_unrelated_visible_source_chip():
    case = RetrievalEvalCase(
        identifier="example-relationship",
        question="Meri shaadi kab hogi?",
        expected_domain="relationships",
        asks_for_timing=True,
    )
    unrelated = [
        {
            "source": "VEDA Astro curated practitioner knowledge packs",
            "section": "Children: family-growth reading with care",
            "topic": "children santan family growth",
            "score": 0.99,
        }
    ]

    result = evaluate_retrieval_case(case, unrelated)

    # The strict source filter removes the bad chip instead of exposing it.
    # Its absence is still a failed live retrieval because marriage has an
    # approved primary pack and that pack should have been retrieved.
    assert result["sources"] == []
    assert "missing_primary_domain_source" in result["failures"]


def test_uncovered_domain_stays_source_free_instead_of_showing_a_plausible_but_wrong_pack():
    case = RetrievalEvalCase(
        identifier="example-no-pack",
        question="Can palm lines reveal my future?",
        expected_domain=None,
        asks_for_timing=False,
    )
    unrelated = [
        {
            "source": "VEDA Astro curated practitioner knowledge packs",
            "section": "Marriage: reading the whole relationship picture",
            "topic": "marriage relationship",
            "score": 0.99,
        }
    ]

    result = evaluate_retrieval_case(case, unrelated)

    assert result["passed"] is True
    assert result["sources"] == []
    assert result["source_free_is_expected"] is True


def test_rag_unavailable_allows_a_source_free_calculated_fallback_path():
    case = RetrievalEvalCase(
        identifier="example-rag-off",
        question="Meri shaadi kab hogi?",
        expected_domain="relationships",
        asks_for_timing=True,
    )

    result = evaluate_retrieval_case(case, [], retrieval_available=False)

    assert result["passed"] is True
    assert result["sources"] == []
