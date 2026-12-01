from app.rule_engine import evaluate_rule_engine, focus_rule_summary


def _planets():
    return [
        {"name": "Sun", "sign": "Aries"},
        {"name": "Moon", "sign": "Cancer"},
        {"name": "Mars", "sign": "Aries"},
        {"name": "Mercury", "sign": "Gemini"},
        {"name": "Jupiter", "sign": "Libra"},
        {"name": "Venus", "sign": "Taurus"},
        {"name": "Saturn", "sign": "Capricorn"},
        {"name": "Rahu", "sign": "Virgo"},
        {"name": "Ketu", "sign": "Pisces"},
    ]


def test_rule_engine_returns_documented_conditions_exceptions_and_strengths():
    engine = evaluate_rule_engine("Libra", _planets())

    assert engine["rule_pack"] == "lahiri-parashari-structured-v2"
    assert engine["domain_strengths"]["career"]["relevant_houses"] == [2, 6, 10, 11]
    assert engine["domain_strengths"]["career"]["house_lords"]
    assert all("dignity" in row and "score" in row for row in engine["domain_strengths"]["career"]["house_lords"])
    assert all({"conditions", "exceptions", "strength_score", "strength_band"}.issubset(row) for row in [*engine["yogas"], *engine["doshas"]])


def test_rule_engine_keeps_exceptions_as_review_not_automatic_cancellation():
    engine = evaluate_rule_engine("Libra", _planets())
    manglik = next(item for item in engine["doshas"] if item["id"] == "manglik")

    assert manglik["status"] == "flagged"
    assert any("not treated as automatic cancellation" in item for item in manglik["exceptions"])


def test_focus_summary_limits_rule_data_to_the_requested_domain():
    summary = focus_rule_summary(evaluate_rule_engine("Libra", _planets()), "relationships")

    assert summary is not None
    assert summary["domain_strength"]["label"] == "marriage and relationships"
    assert all("relationships" in item["applicable_topics"] for item in summary["relevant_doshas"])


def test_structured_matrix_exposes_versioned_catalogue_and_precise_evidence():
    rows = _planets()
    for index, row in enumerate(rows):
        row["longitude"] = index * 30 + 2
    engine = evaluate_rule_engine(
        "Libra",
        rows,
        active_dasha={"mahadasha_lord": "Jupiter", "antardasha_lord": "Venus", "antardasha_end": "2027-05-01"},
    )

    catalogue = engine["rule_catalogue"]
    assert catalogue["planet_in_sign"]["expected_rule_count"] == 108
    assert catalogue["planet_in_house"]["expected_rule_count"] == 108
    assert catalogue["house_lord"]["expected_rule_count"] == 144
    assert catalogue["nakshatra_pada"]["expected_rule_count"] == 108
    assert engine["observed_rule_counts"]["nakshatra_pada"] == 9
    assert any(item["family"] == "graha_drishti" for item in engine["evidence"])
    assert any(item["family"] == "dasha" and item["status"] == "active" for item in engine["evidence"])
