from datetime import date, datetime
from app.astrology import PLANETS, calculate_chart, calculate_multi_system
from app.advanced import BAV_EXPECTED_TOTALS, MUHURAT_EVENT_RULES, _akshavedamsha_sign, _bhamsa_sign, _chaturthamsha_sign, _drekkana_sign, _hora_sign, _khavedamsha_sign, _shashtiamsha_sign, _siddhamsha_sign, _trimshamsha_sign, _vimshopaka_relationship, _vimshamsha_sign, _whole_sign_house, gochar, gochar_dashboard, jaimini, kp_studio, kundli, matchmaking, panchang_month, prashna, strengths, varshaphal, vimshottari_dasha
from app.advanced import muhurat
from app.studios import astrocartography, numerology
from app.nakshatra import nakshatra_studio
from app.yoga import yoga_dosha_analyzer
from app.matchmaking_rules import evaluate_classical_ashtakoota
from app.config import Settings
from app.reports import premium_report
from app.locations import normalise_locations
from app.schemas import AstrocartographyRequest, CalendarMonthRequest, ChartRequest, DashaRequest, GocharDashboardRequest, JaiminiRequest, KPRequest, KundliRequest, MatchmakingRequest, NakshatraRequest, NumerologyRequest, PremiumReportRequest, PrashnaRequest, TransitRequest, VarshaphalRequest, YogaDoshaRequest
from app.schemas import MuhuratRequest

def test_chart_has_all_v1_bodies_and_valid_longitudes(tmp_path):
    request = ChartRequest(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    chart = calculate_chart(request, Settings(ephemeris_path=tmp_path))
    assert chart.ascendant.name == "Ascendant"
    assert {planet.name for planet in chart.planets} == {"Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn", "Rahu", "Ketu"}
    assert all(0 <= planet.longitude < 360 for planet in chart.planets)
    rahu = next(planet.longitude for planet in chart.planets if planet.name == "Rahu")
    ketu = next(planet.longitude for planet in chart.planets if planet.name == "Ketu")
    assert abs(((ketu - rahu) % 360) - 180) < 0.0001


def test_whole_sign_houses_start_at_zero_degrees_of_the_lagna_sign():
    # A late Libra lagna must still make the whole of Libra house one.
    libra_lagna_at_29_degrees = 209.9
    assert _whole_sign_house(180.0, libra_lagna_at_29_degrees) == 1  # Libra
    assert _whole_sign_house(210.0, libra_lagna_at_29_degrees) == 2  # Scorpio
    assert _whole_sign_house(100.0, libra_lagna_at_29_degrees) == 10  # Cancer
    assert _whole_sign_house(140.0, libra_lagna_at_29_degrees) == 11  # Leo
    assert _whole_sign_house(179.9, libra_lagna_at_29_degrees) == 12  # Virgo


def test_multi_system_returns_all_four_calculation_frameworks(tmp_path):
    request = ChartRequest(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    result = calculate_multi_system(request, Settings(ephemeris_path=tmp_path))
    assert set(("vedic_parashari", "kp", "numerology", "western")).issubset(result)
    assert len(result["kp"]["cusps"]) == 12
    assert result["numerology"]["life_path"] == 11
    assert result["western"]["zodiac"] == "Tropical"


def test_dasha_and_kundli_return_structured_deterministic_data(tmp_path):
    common = dict(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    dasha = vimshottari_dasha(DashaRequest(**common, years=5), Settings(ephemeris_path=tmp_path))
    chart = kundli(KundliRequest(**common), Settings(ephemeris_path=tmp_path))
    assert dasha["periods"]
    assert len(dasha["periods"][0]["antardashas"]) == 9
    assert len(chart["houses"]) == 12
    assert len(chart["divisional_charts"]["D7_saptamsa"]) == 9
    assert len(chart["divisional_charts"]["D9_navamsa"]) == 9
    assert len(chart["divisional_charts"]["D10_dashamsa"]) == 9
    expected_vargas = {"D2_hora", "D3_drekkana", "D4_chaturthamsha", "D7_saptamsa", "D9_navamsa", "D10_dashamsa", "D12_dwadashamsha", "D16_shodashamsha", "D20_vimshamsha", "D24_siddhamsha", "D27_bhamsa", "D30_trimshamsha", "D40_khavedamsha", "D45_akshavedamsha", "D60_shashtiamsha"}
    assert expected_vargas.issubset(chart["divisional_ascendants"])
    assert expected_vargas.issubset(chart["divisional_charts"])
    assert chart["divisional_chart_meta"]["D30_trimshamsha"]["birth_time_sensitivity"] == "high"
    assert chart["divisional_chart_meta"]["D60_shashtiamsha"]["use_mode"] == "expert_cross_check"
    assert all(len(chart["divisional_charts"][key]) == 9 for key in expected_vargas)


def test_matchmaking_includes_traceable_marriage_evidence_without_auto_approval(tmp_path):
    first = ChartRequest(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    second = ChartRequest(birth_datetime=datetime(1996, 5, 4, 8, 15), timezone="Asia/Kolkata", latitude=19.076, longitude=72.8777)
    result = matchmaking(MatchmakingRequest(person_a=first, person_b=second, person_a_label="A", person_b_label="B"), Settings(ephemeris_path=tmp_path))

    evidence = result["marriage_matching_evidence"]
    assert evidence["version"] == "marriage-matching-evidence-v3"
    assert evidence["summary"]["status"] in {"baseline_evidence_available", "review_required"}
    assert "pass/fail" in evidence["ashtakoota_review"]["notice"]
    assert result["ashtakoota"]["rule_pack"]["id"] == "ashtakoota-muhurta-chintamani-declared"
    assert len(result["ashtakoota"]["kutas"]) == 8
    assert evidence["pair_manglik"]["status"] in {
        "not_flagged_in_declared_individual_screens",
        "one_individual_screen_flagged_review_required",
        "both_individual_screens_flagged_review_required",
    }
    assert "automatic Manglik dosha-bhanga" in evidence["pair_manglik"]["guardrail"]
    for label in ("A", "B"):
        natal = evidence["natal_relationship_facts"][label]
        d9 = evidence["d9_corroboration"][label]
        assert result["manglik"][label]["flagged"] == (evidence["pair_manglik"]["profiles"][label]["status"] == "flagged")
        assert natal["seventh_lord_placement"]["planet"] == natal["seventh_lord"]
        assert d9["seventh_lord_placement"]["planet"] == d9["seventh_lord"]
        assert d9["venus_placement"]["planet"] == "Venus"
        assert d9["jupiter_placement"]["planet"] == "Jupiter"


def test_matchmaking_interpretation_only_translates_calculated_evidence(tmp_path):
    first = ChartRequest(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    second = ChartRequest(birth_datetime=datetime(1996, 5, 4, 8, 15), timezone="Asia/Kolkata", latitude=19.076, longitude=72.8777)
    result = matchmaking(MatchmakingRequest(person_a=first, person_b=second, person_a_label="A", person_b_label="B"), Settings(ephemeris_path=tmp_path))

    interpretation = result["marriage_matching_evidence"]["interpretation"]
    source_kutas = {item["id"]: item for item in result["ashtakoota"]["kutas"]}
    notes = {item["id"]: item for item in interpretation["kootas"]}
    assert interpretation["version"] == "match-interpretation-v1"
    assert set(notes) == set(source_kutas)
    assert all(notes[key]["score"] == source_kutas[key]["score"] for key in source_kutas)
    assert "approve" in interpretation["guardrail"].lower()
    assert len(interpretation["d9_facts"]) == 2


def test_declared_ashtakoota_tables_expose_exact_koota_evidence_and_scores():
    groom = {"sign": 0, "sign_name": "Aries", "nakshatra": 0, "nakshatra_name": "Ashwini", "pada": 1}
    bride = {"sign": 1, "sign_name": "Taurus", "nakshatra": 1, "nakshatra_name": "Bharani", "pada": 2}
    result = evaluate_classical_ashtakoota(groom, bride)
    by_id = {item["id"]: item for item in result["kutas"]}

    assert result["maximum"] == 36.0
    assert by_id["varna"]["score"] == 1.0
    assert by_id["vashya"]["score"] == 2.0
    assert by_id["tara"]["score"] == 3.0
    assert by_id["yoni"]["score"] == 2.0
    assert by_id["graha_maitri"]["score"] == 3.0
    assert by_id["gana"]["score"] == 6.0
    assert by_id["bhakoot"]["score"] == 0.0
    assert by_id["nadi"]["score"] == 8.0
    assert result["score"] == 25.0


def test_ashtakoota_exception_candidates_never_change_declared_scores():
    groom = {"sign": 6, "sign_name": "Libra", "nakshatra": 0, "nakshatra_name": "Ashwini", "pada": 1}
    bride = {"sign": 1, "sign_name": "Taurus", "nakshatra": 1, "nakshatra_name": "Bharani", "pada": 1}
    bhakoot = evaluate_classical_ashtakoota(groom, bride)
    assert next(item for item in bhakoot["kutas"] if item["id"] == "bhakoot")["score"] == 0.0
    assert any(item["id"] == "bhakoot-same-lord-or-mutual-friends" for item in bhakoot["exception_candidates"])

    same_rasi_nadi = evaluate_classical_ashtakoota(
        {"sign": 0, "sign_name": "Aries", "nakshatra": 0, "nakshatra_name": "Ashwini", "pada": 1},
        {"sign": 0, "sign_name": "Aries", "nakshatra": 6, "nakshatra_name": "Punarvasu", "pada": 2},
    )
    assert next(item for item in same_rasi_nadi["kutas"] if item["id"] == "nadi")["score"] == 0.0
    assert any(item["id"] == "nadi-declared-same-star-rasi-pada-review" for item in same_rasi_nadi["exception_candidates"])


def test_core_divisional_sign_rules_cover_odd_even_and_unequal_segments():
    assert _hora_sign(1.0) == (4, 1)  # Aries first Hora -> Leo
    assert _hora_sign(16.0) == (3, 2)  # Aries second Hora -> Cancer
    assert _hora_sign(31.0) == (3, 1)  # Taurus first Hora -> Cancer
    assert _drekkana_sign(11.0) == (4, 2)  # Aries second Drekkana -> Leo
    assert _chaturthamsha_sign(23.0) == (9, 4)  # Aries fourth part -> Capricorn
    assert _siddhamsha_sign(1.0) == (4, 1)  # Odd-sign D24 starts Leo
    assert _siddhamsha_sign(31.0) == (3, 1)  # Even-sign D24 starts Cancer
    assert _vimshamsha_sign(1.0) == (0, 1)  # Movable D20 starts Aries
    assert _vimshamsha_sign(31.0) == (8, 1)  # Fixed D20 starts Sagittarius
    assert _bhamsa_sign(1.0) == (0, 1)  # Fire-sign D27 starts Aries
    assert _bhamsa_sign(31.0) == (3, 1)  # Earth-sign D27 starts Cancer
    assert _trimshamsha_sign(0.0) == (0, 1)  # Aries first unequal segment -> Aries
    assert _trimshamsha_sign(6.0) == (10, 2)  # Aries second unequal segment -> Aquarius
    assert _trimshamsha_sign(31.0) == (1, 1)  # Taurus first unequal segment -> Taurus
    assert _khavedamsha_sign(0.1) == (0, 1)  # Odd-sign D40 starts Aries
    assert _khavedamsha_sign(30.1) == (6, 1)  # Even-sign D40 starts Libra
    assert _akshavedamsha_sign(0.1) == (0, 1)  # Movable D45 starts Aries
    assert _akshavedamsha_sign(30.1) == (4, 1)  # Fixed D45 starts Leo
    assert _shashtiamsha_sign(0.1) == (0, 1)  # D60 starts from the natal sign
    assert _shashtiamsha_sign(30.1) == (1, 1)  # D60 starts from Taurus here


def test_vimshopaka_uses_declared_compound_friendship_for_varga_viswa():
    natal_signs = {"Sun": "Aries", "Moon": "Taurus", "Venus": "Leo"}
    temporary_friend_houses = {2, 3, 4, 10, 11, 12}
    sun_moon = _vimshopaka_relationship("Sun", "Moon", natal_signs, temporary_friend_houses)
    sun_venus = _vimshopaka_relationship("Sun", "Venus", natal_signs, temporary_friend_houses)
    assert sun_moon["grade"] == "great_friend"  # natural friend + temporary friend
    assert sun_venus["grade"] == "great_enemy"  # natural enemy + temporary enemy


def test_gochar_strengths_and_prashna_return_facts(tmp_path):
    settings = Settings(ephemeris_path=tmp_path)
    common = dict(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    transit = gochar(TransitRequest(**common), settings)["planets"]
    assert transit
    assert all("speed_longitude_deg_day" in planet for planet in transit)
    assert any(abs(planet["speed_longitude_deg_day"]) > 0 for planet in transit)
    strength = strengths(ChartRequest(**common), settings)
    assert len(strength["shadbala_components"]) == 7
    assert len(strength["sarvashtakavarga"]["houses_from_lagna"]) == 12
    assert set(strength["bhinna_ashtakavarga"]) == {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"}
    assert {planet: values["total"] for planet, values in strength["bhinna_ashtakavarga"].items()} == BAV_EXPECTED_TOTALS
    assert strength["sarvashtakavarga"]["total"] == 337
    assert strength["checksums"]["valid"] is True
    ashta_pack = strength["explanatory_pack"]
    assert ashta_pack["source"]["license_status"] == "original"
    assert len(ashta_pack["highest_bindu_houses"]) == 3
    assert len(ashta_pack["lowest_bindu_houses"]) == 3
    assert any(row["components"]["cheshta_motion_index"] > 0 for row in strength["shadbala_components"])
    vimshopaka = strength["vimshopaka_bala"]
    assert vimshopaka["rule_pack"]["scheme"] == "shodashavarga"
    assert vimshopaka["checksums"] == {"chart_count": 16, "weight_total": 20.0, "valid": True}
    assert len(vimshopaka["planet_scores"]) == 7
    assert all(len(planet["varga_breakdown"]) == 16 and 0 <= planet["score"] <= 20 for planet in vimshopaka["planet_scores"])
    assert next(chart for chart in vimshopaka["chart_weights"] if chart["chart"] == "D60_shashtiamsha")["weight"] == 4.0
    question = PrashnaRequest(question="What should I focus on?", question_datetime=datetime(2026, 10, 17, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    assert prashna(question, settings)["lagna"]["name"] == "Ascendant"


def test_jaimini_engine_returns_transparent_rule_pack(tmp_path):
    request = JaiminiRequest(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090, years=72)
    result = jaimini(request, Settings(ephemeris_path=tmp_path))
    assert [row["karaka"] for row in result["chara_karakas"]] == ["Atmakaraka", "Amatyakaraka", "Bhratrikaraka", "Matrikaraka", "Putrakaraka", "Gnatikaraka", "Darakaraka"]
    assert len(result["chara_karakas"]) == 7
    assert result["karakamsha"]["atmakaraka"] == result["chara_karakas"][0]["planet"]
    assert result["arudha_lagna"]["sign"] in {"Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces"}
    assert result["jaimini_aspects"]
    assert result["chara_dasha_periods"]
    assert "Seven-karaka" in result["rule_pack"]["chara_karakas"]
    assert result["explanatory_pack"]["title"] == "Jaimini review pack"
    assert result["explanatory_pack"]["source"]["license_status"] == "original"


def test_varshaphal_returns_solar_return_tajika_and_mudda_timeline(tmp_path):
    request = VarshaphalRequest(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090, year=2026)
    result = varshaphal(request, Settings(ephemeris_path=tmp_path))
    assert result["year"] == 2026
    assert result["varsha_pravesh"]["ascendant_sign"]
    assert result["muntha"]["age_completed"] == 31
    assert result["varshesha"]["planet"]
    assert result["mudda_dasha"]
    assert "Lahiri sidereal Sun longitude return" in result["rule_pack"]["varsha_pravesh"]


def test_personal_gochar_dashboard_returns_daily_and_ingress_views(tmp_path):
    request = GocharDashboardRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        transit_datetime=datetime(2026, 10, 17, 10, 30), range_days=7,
    )
    result = gochar_dashboard(request, Settings(ephemeris_path=tmp_path))
    assert result["range_days"] == 7
    assert len(result["daily_overview"]) == 7
    assert result["current"]["sade_sati"]["phase"]
    assert all("moon_sign" in day and "sade_sati_phase" in day for day in result["daily_overview"])
    assert all({"planet", "from_sign", "to_sign", "detected_local_datetime"}.issubset(event) for event in result["upcoming_ingresses"])


def test_premium_report_contains_a_pdf_document(tmp_path):
    request = PremiumReportRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        profile_name="Test profile", gochar_range_days=7, varshaphal_year=2026,
    )
    report = premium_report(request, Settings(ephemeris_path=tmp_path))
    assert report.startswith(b"%PDF")
    assert len(report) > 5_000


def test_panchang_month_returns_daily_calendar_and_muhurat_windows():
    result = panchang_month(CalendarMonthRequest(month=date(2026, 2, 1), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090, event="marriage"))
    assert result["month"] == "2026-02-01"
    assert len(result["days"]) == 28
    assert result["days"][0]["tithi"]["name"]
    assert "rahu_kaal" in result["days"][0]
    assert all("muhurat_windows" in day for day in result["days"])


def test_muhurat_exposes_its_planning_scope():
    result = muhurat(MuhuratRequest(date=date(2026, 2, 1), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090, event="marriage"))
    assert result["explanatory_pack"]["title_hi"] == "मुहूर्त योजना पैक"
    assert "regional Panchang differences" in result["explanatory_pack"]["not_included"]


def test_muhurat_finder_returns_location_bound_range_windows_and_event_aliases():
    result = muhurat(MuhuratRequest(
        date=date(2026, 2, 1), end_date=date(2026, 2, 3), timezone="Asia/Kolkata",
        latitude=28.6139, longitude=77.2090, event="business",
    ))
    assert result["event"] == "business_launch"
    assert result["event_label"] == "Business launch"
    assert result["date_range"] == {"start": "2026-02-01", "end": "2026-02-03", "days": 3}
    assert result["location"]["timezone"] == "Asia/Kolkata"
    assert result["rules_applied"]["excluded"] == ["Rahu Kaal"]
    assert result["rules_applied"]["event_specific_screen"]["nakshatras"]
    assert result["rules_applied"]["event_specific_screen"]["tithi_days"]
    assert {item["date"] for item in result["daily_summary"]} <= {"2026-02-01", "2026-02-02", "2026-02-03"}
    assert all("outside Rahu Kaal" in item["rules"] for item in result["windows"])
    assert all("event-specific weekday, tithi and Nakshatra screen" in item["rules"] for item in result["windows"])
    assert all(item["date"] in {"2026-02-01", "2026-02-02", "2026-02-03"} for item in result["windows"])


def test_muhurat_finder_supports_a_distinct_office_inauguration_event():
    result = muhurat(MuhuratRequest(
        date=date(2026, 2, 1), end_date=date(2026, 2, 3), timezone="Asia/Kolkata",
        latitude=28.6139, longitude=77.2090, event="office inauguration",
    ))
    assert result["event"] == "office_inauguration"
    assert result["event_label"] == "Office inauguration"
    assert result["rules_applied"]["event_specific_screen"]["weekday_numbers"] == [0, 2, 3, 4]


def test_muhurat_event_rule_packs_are_not_generic_copies():
    home = MUHURAT_EVENT_RULES["griha_pravesh"]
    vehicle = MUHURAT_EVENT_RULES["vehicle_purchase"]

    assert "Uttara Bhadrapada" in home["nakshatras"]
    assert "Shatabhisha" in vehicle["nakshatras"]
    assert "Shatabhisha" not in home["nakshatras"]
    assert 1 in vehicle["tithis"] and 1 not in home["tithis"]
    assert vehicle["weekdays"] != home["weekdays"]


def test_kundli_exposes_bilingual_divisional_explanatory_packs(tmp_path):
    request = KundliRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
    )
    result = kundli(request, Settings(ephemeris_path=tmp_path))
    packs = result["explanatory_packs"]
    assert set(packs) == set(result["divisional_chart_meta"])
    assert packs["D10_dashamsa"]["label_hi"] == "D10 दशांश"
    assert packs["D60_shashtiamsha"]["birth_time_sensitivity"] == "extreme"
    assert "not a job" in packs["D10_dashamsa"]["caution"]
    assert packs["D9_navamsa"]["calculated_facts"]["ascendant_sign"]
    assert packs["D60_shashtiamsha"]["source"]["type"] == "original_editorial"


def test_kp_studio_returns_cusps_significators_and_event_rules(tmp_path):
    request = KPRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        event="marriage",
    )
    result = kp_studio(request, Settings(ephemeris_path=tmp_path))
    assert len(result["cusps"]) == 12
    assert len(result["points"]) == 10
    assert len(result["significators"]) == 9
    assert result["event_timing"]["target_houses"] == [2, 7, 11]
    assert result["event_timing"]["cards"]
    assert result["ruling_planets"]
    assert result["event_timing"]["cusp_decision_chains"]
    assert result["event_timing"]["ranked_significators"]
    assert result["event_timing"]["hierarchy_weights"]["cusp_sub_lord"] > result["event_timing"]["hierarchy_weights"]["sign_lordship"]
    assert all({"rank", "event_score", "hierarchy"}.issubset(item) for item in result["event_timing"]["ranked_significators"])
    assert result["explanatory_pack"]["source"]["license_status"] == "original"
    assert result["explanatory_pack"]["title_hi"] == "KP साक्ष्य समीक्षा पैक"


def test_kp_studio_supports_children_event_houses(tmp_path):
    request = KPRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        event="children",
    )
    result = kp_studio(request, Settings(ephemeris_path=tmp_path))
    assert result["event_timing"]["target_houses"] == [2, 5, 11]


def test_kp_studio_supports_education_event_houses(tmp_path):
    request = KPRequest(
        birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090,
        event="education",
    )
    result = kp_studio(request, Settings(ephemeris_path=tmp_path))
    assert result["event_timing"]["target_houses"] == [2, 4, 5, 9, 11]


def test_location_search_normalises_city_coordinates_and_timezone():
    locations = normalise_locations({"results": [{"name": "Delhi", "admin1": "National Capital Territory of Delhi", "country": "India", "latitude": 28.6139, "longitude": 77.209, "timezone": "Asia/Kolkata"}]})
    assert locations == [{"label": "Delhi, National Capital Territory of Delhi, India", "latitude": 28.6139, "longitude": 77.209, "timezone": "Asia/Kolkata"}]


def test_numerology_and_astrocartography_return_traceable_studios(tmp_path):
    common = dict(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    numbers = numerology(NumerologyRequest(**common, full_name="Vinay Pathak", year=2026))
    assert numbers["system"] == "Pythagorean numerology"
    assert next(row for row in numbers["core_numbers"] if row["key"] == "life_path")["value"] == 11
    world_map = astrocartography(AstrocartographyRequest(**common), Settings(ephemeris_path=tmp_path))
    assert len(world_map["lines"]) == len(PLANETS) * 4
    assert {line["angle"] for line in world_map["lines"]} == {"MC", "IC", "ASC", "DSC"}
    assert all(-180 <= point[0] <= 180 for line in world_map["lines"] for point in line["coordinates"])


def test_yoga_dosha_returns_transparent_screening_rules(tmp_path):
    common = dict(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    result = yoga_dosha_analyzer(YogaDoshaRequest(**common), Settings(ephemeris_path=tmp_path))
    assert result["chart_basis"]["ayanamsa"] == "Lahiri sidereal"
    assert result["doshas"]
    assert all({"name", "status", "rule"}.issubset(row) for row in [*result["yogas"], *result["doshas"]])
    assert result["curated_yoga_dosha_bhanga_pack"]["id"] == "lahiri-parashari-yoga-dosha-bhanga-v3"
    assert isinstance(result["bhanga_review"], list)


def test_nakshatra_studio_cycles_vimshottari_lords_for_all_27_nakshatras(tmp_path):
    common = dict(birth_datetime=datetime(1995, 8, 15, 10, 30), timezone="Asia/Kolkata", latitude=28.6139, longitude=77.2090)
    result = nakshatra_studio(NakshatraRequest(**common), Settings(ephemeris_path=tmp_path))
    assert len(result["planets"]) == 9
    assert result["moon"]["lord"]
    assert all(row["lord"] in {"Ketu", "Venus", "Sun", "Moon", "Mars", "Rahu", "Jupiter", "Saturn", "Mercury"} for row in result["planets"])

