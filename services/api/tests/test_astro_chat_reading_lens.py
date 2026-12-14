from datetime import datetime

from app.astro_chat import (
    _advanced_cross_check,
    _answer_validation_issues,
    _grounded_answer_contract,
    _build_grounded_answer_context,
    _rule_to_answer_evidence,
    _select_grounded_passages,
    _verified_reading_lens,
)
from app.config import Settings
from app.rule_engine import evaluate_rule_engine
from app.schemas import AstroChatRequest


def _chart_context():
    return {
        "ascendant": {"sign": "Libra", "nakshatra": "Swati"},
        "planets": [
            {"name": "Sun", "sign": "Scorpio", "nakshatra": "Anuradha"},
            {"name": "Moon", "sign": "Virgo", "nakshatra": "Hasta"},
            {"name": "Mercury", "sign": "Libra", "nakshatra": "Swati"},
            {"name": "Venus", "sign": "Cancer", "nakshatra": "Pushya"},
            {"name": "Mars", "sign": "Cancer", "nakshatra": "Ashlesha"},
            {"name": "Jupiter", "sign": "Leo", "nakshatra": "Magha"},
            {"name": "Saturn", "sign": "Pisces", "nakshatra": "Uttara Bhadrapada"},
            {"name": "Rahu", "sign": "Virgo", "nakshatra": "Hasta"},
            {"name": "Ketu", "sign": "Pisces", "nakshatra": "Uttara Bhadrapada"},
        ],
        "current_vimshottari_period": {"lord": "Rahu", "antardasha_lord": "Mercury"},
    }


def test_career_reading_lens_has_relevant_houses_lords_and_significators():
    lens = _verified_reading_lens("What should I consider before a career change?", _chart_context())

    assert lens["focus"] == "career and work"
    assert [item["house_from_lagna"] for item in lens["relevant_houses_and_lords"]] == [10, 6, 2, 11]
    tenth_house = lens["relevant_houses_and_lords"][0]
    assert tenth_house == {
        "house_from_lagna": 10,
        "sign": "Cancer",
        "lord": "Moon",
        "lord_sign": "Virgo",
        "lord_house_from_lagna": 12,
    }
    assert {item["planet"] for item in lens["natural_significators"]} == {"Sun", "Saturn", "Mercury"}


def test_timing_question_uses_whole_chart_review_without_inventing_a_life_domain():
    lens = _verified_reading_lens("How should I read my dasha and current transit?", _chart_context())

    assert lens["focus"] == "current timing and the whole-chart context"
    assert lens["active_topics"] == ["gochar", "dasha"]
    assert lens["active_timing"]["lord"] == "Rahu"


def test_topic_cross_check_combines_only_relevant_d9_planets_with_vimshopaka(tmp_path):
    request = AstroChatRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30),
        timezone="Asia/Kolkata",
        latitude=28.6139,
        longitude=77.2090,
        question="Meri shadi kab hogi?",
    )
    lens = _verified_reading_lens(request.question, _chart_context())
    result = _advanced_cross_check(
        request,
        Settings(ephemeris_path=tmp_path),
        "relationships",
        lens["relevant_houses_and_lords"],
        lens["natural_significators"],
    )

    assert result is not None
    topic_strength = result["topic_varga_vimshopaka"]
    assert topic_strength["division"] == "D9_navamsa"
    assert topic_strength["rule_pack"]["scheme"] == "shodashavarga"
    assert topic_strength["relevant_planets"]
    assert all(0 <= row["score"] <= 20 for row in topic_strength["relevant_planets"])
    assert all(row["topic_varga_contribution"] is not None for row in topic_strength["relevant_planets"])


def test_rule_to_answer_layer_keeps_only_observed_relationship_evidence():
    context = _chart_context()
    context["rule_engine"] = evaluate_rule_engine(
        "Libra",
        [{"name": item["name"], "sign": item["sign"]} for item in context["planets"]],
    )
    lens = _verified_reading_lens("Kya meri kundali mein Manglik dosh hai?", context)
    layer = _rule_to_answer_evidence("Kya meri kundali mein Manglik dosh hai?", lens)

    assert layer["domain_focus"] == "relationships and marriage"
    assert layer["reply_policy"]["mention_rule_names"] is True
    assert len(layer["observed_rules"]) <= 2
    assert all(item["status"] in {"present", "review", "flagged", "mitigating-review"} for item in layer["observed_rules"])
    assert {item["id"] for item in layer["observed_rules"]}.issubset({
        item["id"] for item in [*lens["rule_engine_review"]["relevant_yogas"], *lens["rule_engine_review"]["relevant_doshas"]]
    })


def test_rule_to_answer_layer_treats_advanced_checks_as_non_timing_support():
    lens = _verified_reading_lens("Meri shadi kab hogi?", _chart_context())
    layer = _rule_to_answer_evidence(
        "Meri shadi kab hogi?",
        lens,
        {
            "divisional_chart": {"name": "D9 Navamsa", "selected_placements": [{"planet": "Venus", "sign": "Cancer", "house_from_divisional_lagna": 7}]},
            "topic_varga_vimshopaka": {"relevant_planets": [{"planet": "Venus", "band": "moderate support", "topic_varga_relationship": "friend"}]},
            "kp": {"event_house_set": [2, 7, 11], "candidate_significator_planets": ["Venus", "Moon"]},
        },
    )

    assert layer["reply_policy"]["mention_rule_names"] is False
    assert layer["advanced_cross_checks"]["divisional_chart"]["name"] == "D9 Navamsa"
    assert "do not prove an outcome or create a date" in layer["advanced_cross_checks"]["limitation"]


def test_grounded_context_keeps_each_combined_domain_separate_and_excludes_unasked_facts():
    question = "After studying abroad, how will my career and savings develop?"
    semantic_plan = {
        "primary_domain": "foreign",
        "supporting_domains": ["career", "wealth"],
        "all_domains": ["foreign", "career", "wealth"],
        "intent": "reading",
        "components": [],
        "relation": "combined",
        "requires_compositional_reply": True,
    }
    lens = _verified_reading_lens(question, _chart_context(), semantic_plan)
    passages = [
        {"source": "Approved", "section": "Foreign", "topic": "foreign study abroad", "text": "Foreign study context"},
        {"source": "Approved", "section": "Career", "topic": "career work", "text": "Career context"},
        {"source": "Approved", "section": "Money", "topic": "wealth income", "text": "Savings context"},
        {"source": "Approved", "section": "Property", "topic": "property home", "text": "Unasked property context"},
    ]

    grounded = _build_grounded_answer_context(question, _chart_context(), lens, {}, passages)

    assert grounded["question_domains"] == ["foreign", "career", "wealth"]
    evidence_domains = [item["domain"] for item in grounded["calculated_chart_facts"]["question_scoped_domain_evidence"]]
    assert evidence_domains == ["foreign", "career", "wealth"]
    assert "relevant_houses_and_lords" not in grounded["calculated_chart_facts"]
    assert [item["section"] for item in grounded["approved_reference_passages"]] == ["Foreign", "Career", "Money"]


def test_grounded_passage_selection_does_not_fill_context_with_an_unasked_domain():
    selected = _select_grounded_passages(
        [
            {"source": "Approved", "section": "Career", "topic": "career work", "text": "Career context"},
            {"source": "Approved", "section": "Property", "topic": "property home", "text": "Property context"},
            {"source": "Approved", "section": "Money", "topic": "wealth income", "text": "Savings context"},
        ],
        ["career", "wealth"],
    )

    assert [item["section"] for item in selected] == ["Career", "Money"]


def test_grounded_answer_contract_requires_all_domains_and_server_owned_timing():
    question = "After studying abroad, when can my career and savings improve?"
    semantic_plan = {
        "primary_domain": "foreign",
        "supporting_domains": ["career", "wealth"],
        "all_domains": ["foreign", "career", "wealth"],
        "intent": "timing",
        "components": ["foreign_study_to_job"],
        "relation": "sequence",
        "requires_compositional_reply": True,
    }
    intent_analysis = {
        "question_form": "timing",
        "relation": "sequence",
        "answer_requirements": {
            "opening": "timing_result",
            "answer_each_clause_in_order": True,
        },
    }

    contract = _grounded_answer_contract(question, "English", semantic_plan, intent_analysis)

    assert contract["must_address_domains_in_order"] == ["foreign", "career", "wealth"]
    assert contract["must_resolve_intent_components"] == ["foreign_study_to_job"]
    assert contract["answer_each_clause_in_order"] is True
    assert "server alone" in contract["timing_policy"]


def test_output_validator_rejects_timing_leaks_unsafe_outcomes_and_unscoped_planets():
    timing_issues = _answer_validation_issues(
        "Career prospects improve in April 2027.",
        "When can my career improve?",
        "English",
        has_server_timing=True,
        allowed_fact_text="mercury",
    )
    medical_issues = _answer_validation_issues(
        "You will recover completely after surgery.",
        "When will I recover after surgery?",
        "English",
        allowed_fact_text="mercury",
    )
    planet_issues = _answer_validation_issues(
        "Saturn in your chart makes this outcome certain.",
        "Will my career improve?",
        "English",
        allowed_fact_text="mercury",
    )

    assert "model_timing_leak" in timing_issues
    assert "unsafe_medical_outcome" in medical_issues
    assert "unsupported_calculated_fact:saturn" in planet_issues
