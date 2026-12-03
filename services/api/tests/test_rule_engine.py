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


def test_curated_yoga_dosha_bhanga_pack_keeps_mitigation_as_review():
    rows = _planets()
    rows_by_name = {row["name"]: row for row in rows}
    rows_by_name["Sun"].update({"sign": "Aries", "longitude": 2})
    rows_by_name["Mercury"].update({"sign": "Aries", "longitude": 5})
    rows_by_name["Moon"].update({"sign": "Aries", "longitude": 8})
    rows_by_name["Mars"].update({"sign": "Aries", "longitude": 10})
    rows_by_name["Rahu"].update({"sign": "Aries", "longitude": 4})
    rows_by_name["Ketu"].update({"sign": "Libra", "longitude": 184})
    engine = evaluate_rule_engine("Libra", rows)

    assert engine["yoga_dosha_bhanga_pack"]["id"] == "lahiri-parashari-yoga-dosha-bhanga-v3"
    assert next(item for item in engine["yogas"] if item["id"] == "budha-aditya")["status"] == "present"
    assert next(item for item in engine["yogas"] if item["id"] == "chandra-mangala")["status"] == "present"
    assert next(item for item in engine["doshas"] if item["id"] == "grahan-sun")["status"] == "review"
    assert any(item["id"] == "manglik-dignity" and item["status"] == "mitigating-review" for item in engine["bhanga_review"])


def test_expanded_pack_detects_mahapurusha_and_neutral_node_patterns():
    rows = _planets()
    by_name = {row["name"]: row for row in rows}
    by_name["Jupiter"].update({"sign": "Aries", "longitude": 6})
    by_name["Rahu"].update({"sign": "Aries", "longitude": 4})
    by_name["Saturn"].update({"sign": "Aries", "longitude": 3})
    engine = evaluate_rule_engine("Libra", rows)

    assert next(item for item in engine["yogas"] if item["id"] == "ruchaka")["status"] == "present"
    assert next(item for item in engine["yogas"] if item["id"] == "sasa")["status"] == "not present"
    assert next(item for item in engine["doshas"] if item["id"] == "guru-chandal")["status"] == "review"
    assert next(item for item in engine["doshas"] if item["id"] == "shrapit")["status"] == "review"
    assert "curse" in next(item for item in engine["doshas"] if item["id"] == "shrapit")["exceptions"][0]


def test_neecha_bhanga_uses_the_debilitated_planets_exaltation_sign_lord():
    rows = _planets()
    by_name = {row["name"]: row for row in rows}
    by_name["Sun"]["sign"] = "Libra"  # Sun is debilitated; Aries lord Mars is in a Lagna Kendra.
    engine = evaluate_rule_engine("Libra", rows)

    review = next(item for item in engine["bhanga_review"] if item["id"] == "neecha-bhanga-kendra-lagna:sun")
    assert "Mars" in review["evidence"][-1]


def test_focus_summary_excludes_general_only_patterns_from_personal_topics():
    summary = focus_rule_summary(evaluate_rule_engine("Libra", _planets()), "relationships")

    assert summary is not None
    assert all("relationships" in item["applicable_topics"] for item in summary["relevant_yogas"])
    assert all("relationships" in item["applicable_topics"] for item in summary["relevant_doshas"])


def test_v3_pack_adds_moon_yogas_and_parivartana_with_review_safe_strength_evidence():
    rows = _planets()
    by_name = {row["name"]: row for row in rows}
    # Moon in Cancer: Mars is second, Saturn twelfth, and Mercury/Jupiter/Venus
    # occupy the configured 6/7/8-from-Moon Adhi screen. Mars/Sun also make
    # a sign exchange, which must remain a contextual review signal.
    by_name["Moon"].update({"sign": "Cancer", "longitude": 95})
    by_name["Mars"].update({"sign": "Leo", "longitude": 125})
    by_name["Saturn"].update({"sign": "Gemini", "longitude": 65})
    by_name["Mercury"].update({"sign": "Sagittarius", "longitude": 245})
    by_name["Jupiter"].update({"sign": "Capricorn", "longitude": 275})
    by_name["Venus"].update({"sign": "Aquarius", "longitude": 305})
    engine = evaluate_rule_engine("Aries", rows)

    sunapha = next(item for item in engine["yogas"] if item["id"] == "sunapha")
    anapha = next(item for item in engine["yogas"] if item["id"] == "anapha")
    durudhara = next(item for item in engine["yogas"] if item["id"] == "durudhara")
    adhi = next(item for item in engine["yogas"] if item["id"] == "adhi")
    parivartana = next(item for item in engine["yogas"] if item["id"] == "parivartana")

    assert sunapha["status"] == "present"
    assert anapha["status"] == "present"
    assert durudhara["status"] == "present"
    assert adhi["status"] == "review"
    assert parivartana["status"] == "review"
    assert all("strength_score" in item and "exceptions" in item for item in (sunapha, anapha, durudhara, adhi, parivartana))


def test_v3_kaal_sarp_and_manglik_expose_context_without_automatic_cancellation():
    rows = _planets()
    by_name = {row["name"]: row for row in rows}
    for index, name in enumerate(("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")):
        by_name[name].update({"sign": "Aries", "longitude": 2 + index * 3})
    by_name["Rahu"].update({"sign": "Aries", "longitude": 1})
    by_name["Ketu"].update({"sign": "Libra", "longitude": 181})
    engine = evaluate_rule_engine("Aries", rows)

    kaal_sarp = next(item for item in engine["doshas"] if item["id"] == "kaal-sarp")
    manglik = next(item for item in engine["doshas"] if item["id"] == "manglik")

    assert kaal_sarp["status"] == "review"
    assert kaal_sarp["pattern_coverage"]["method"] == "precise longitude node-axis screen"
    assert kaal_sarp["pattern_coverage"]["variant"] == "Ananta"
    assert manglik["pattern_coverage"]["triggered_reference_count"] >= 1
    assert any(item["id"] == "kaal-sarp-axis-review" for item in engine["bhanga_review"])
    assert any(item["id"] == "manglik-reference-coverage" for item in engine["bhanga_review"])
