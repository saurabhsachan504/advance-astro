import json

from fastapi import HTTPException

from app.quality_eval import (
    EVALUATION_CASES,
    ENGLISH_DIRECT_EVALUATION_CASES,
    REAL_WORLD_EVALUATION_CASES,
    SMOKE_EVALUATION_CASES,
    SPECIALIST_EVALUATION_CASES,
    EvalCase,
    _UNSOLICITED_RULE_LABELS,
    _apply_family_sequence_check,
    _extract_question_bank_cases,
    _is_transient_request_error,
    evaluate_answer,
    load_question_bank_json,
)


def test_quality_suite_uses_every_approved_reference_question_and_keeps_smoke_coverage():
    assert len(EVALUATION_CASES) == 115
    assert {case.language for case in EVALUATION_CASES} == {"hinglish", "english"}
    assert sum(case.expects_timing for case in EVALUATION_CASES) == 24
    assert len(SPECIALIST_EVALUATION_CASES) == 7
    assert len(ENGLISH_DIRECT_EVALUATION_CASES) == 8
    assert len(SMOKE_EVALUATION_CASES) == 36
    assert {case.language for case in SMOKE_EVALUATION_CASES} == {"hindi", "hinglish", "english"}


def test_real_world_regression_suite_has_one_hundred_multilingual_cases_and_followup_coverage():
    assert len(REAL_WORLD_EVALUATION_CASES) == 100
    assert {case.language for case in REAL_WORLD_EVALUATION_CASES} == {"hindi", "hinglish", "english"}
    assert sum(case.language == "hindi" for case in REAL_WORLD_EVALUATION_CASES) == 34
    assert sum(case.language == "hinglish" for case in REAL_WORLD_EVALUATION_CASES) == 33
    assert sum(case.language == "english" for case in REAL_WORLD_EVALUATION_CASES) == 33
    assert all(case.requires_direct_prefix for case in REAL_WORLD_EVALUATION_CASES if case.language != "english")
    assert any(case.history for case in REAL_WORLD_EVALUATION_CASES)
    assert sum(case.expects_timing for case in REAL_WORLD_EVALUATION_CASES) >= 12


def test_500_question_bank_parser_keeps_all_numbered_questions_and_batch_domains():
    source = "\n".join(f"{number}. Kya mera sawal number {number} hai?" for number in range(1, 501))

    cases = _extract_question_bank_cases(source)

    assert len(cases) == 500
    assert cases[0].identifier == "batch-001" and cases[0].expected_domain == "career"
    assert cases[100].expected_domain == "wealth"
    assert cases[250].expected_domain == "education"
    assert cases[499].expected_domain is None
    assert all(case.requires_direct_prefix for case in cases)


def test_structured_500_question_json_suite_keeps_private_metadata_and_marriage_domain(tmp_path):
    languages = ("English", "Hinglish", "Hindi")
    questions = [
        {
            "id": f"MAR-{number:03d}",
            "language": languages[(number - 1) % len(languages)],
            "question": f"When will my marriage prospects improve case {number}?",
            "subcategory": "Marriage Timing & Delay",
            "complexity": "medium",
            "astro_focus": ["seventh house", "dasha"],
        }
        for number in range(1, 501)
    ]
    suite_path = tmp_path / "marriage_500_test_suite.json"
    suite_path.write_text(
        json.dumps(
            {
                "suite_name": "Marriage & Life Partner Astrology Test Suite",
                "category": "Marriage",
                "total_questions": 500,
                "questions": questions,
            }
        ),
        encoding="utf-8",
    )

    suite_name, cases = load_question_bank_json(suite_path)

    assert suite_name == "Marriage & Life Partner Astrology Test Suite"
    assert len(cases) == 500
    assert cases[0].identifier == "MAR-001"
    assert cases[0].expected_domain == "relationships"
    assert cases[0].category == "Marriage"
    assert cases[0].subcategory == "Marriage Timing & Delay"
    assert cases[0].complexity == "medium"
    assert cases[0].astro_focus == ("seventh house", "dasha")
    assert cases[1].language == "hinglish" and cases[1].requires_direct_prefix is True
    assert cases[2].language == "hindi" and cases[2].requires_direct_prefix is True


def test_500_question_bank_requires_the_current_direct_answer_prefix():
    case = EvalCase(
        "batch-001",
        "hinglish",
        "Kya meri job safe hai?",
        expected_domain="career",
        requires_direct_prefix=True,
    )
    result = evaluate_answer(
        case,
        {"answer": "\u0926\u0947\u0916\u093f\u090f, \u0915\u0930\u093f\u092f\u0930 \u092e\u0947\u0902 \u0905\u0928\u0941\u0915\u0942\u0932 \u0938\u0902\u0915\u0947\u0924 \u0939\u0948\u0902\u0964", "rag_used": False, "sources": []},
    )

    assert "direct_answer_prefix_missing" in result["failures"]


def test_500_question_bank_accepts_visible_server_timing_without_internal_marker():
    case = EvalCase(
        "batch-005",
        "hinglish",
        "Mera promotion kab hoga?",
        expected_domain="career",
        expects_timing=True,
        requires_direct_prefix=True,
    )
    result = evaluate_answer(
        case,
        {
            "answer": (
                "\u0909\u0924\u094d\u0924\u0930: \u0915\u0930\u093f\u092f\u0930 \u092e\u0947\u0902 \u0905\u0928\u0941\u0915\u0942\u0932 \u092c\u0926\u0932\u093e\u0935 \u0915\u0947 \u0938\u0902\u0915\u0947\u0924 \u092c\u0928 \u0930\u0939\u0947 \u0939\u0948\u0902\u0964 "
                "\u0926\u0936\u093e \u0915\u0947 \u0939\u093f\u0938\u093e\u092c \u0938\u0947, \u0905\u0915\u094d\u091f\u0942\u092c\u0930 2028 \u0938\u0947 \u0926\u093f\u0938\u0902\u092c\u0930 2028 \u0915\u0947 \u092c\u0940\u091a \u092a\u0926\u094b\u0928\u094d\u0928\u0924\u093f \u0915\u0947 \u092a\u094d\u0930\u092c\u0932 \u092f\u094b\u0917 \u092c\u0928 \u0930\u0939\u0947 \u0939\u0948\u0902\u0964"
            ),
            "rag_used": False,
            "sources": [],
        },
    )

    assert result["passed"] is True


def test_english_direct_timing_accepts_the_calculated_month_year_window():
    case = EvalCase(
        "english-direct-marriage",
        "english",
        "When am I likely to get married?",
        expected_domain="relationships",
        expects_timing=True,
    )
    result = evaluate_answer(
        case,
        {
            "answer": (
                "Marriage prospects look supportive. Based on the calculated dasha period, "
                "the strongest window for commitment and marriage is from October 2027 to March 2028."
            ),
            "rag_used": False,
            "sources": [],
        },
    )

    assert result["passed"] is True


def test_500_question_bank_allows_one_server_timing_window_for_a_direct_kya_answer():
    case = EvalCase(
        "batch-002",
        "hinglish",
        "Kya meri kundali mein sarkari naukri ka yog hai?",
        expected_domain="career",
        requires_direct_prefix=True,
    )
    result = evaluate_answer(
        case,
        {
            "answer": (
                "उत्तर: हाँ, सरकारी सेवा से जुड़े अवसरों के संकेत अनुकूल दिखाई देते हैं। "
                "दशा के हिसाब से, सितंबर 2027 से नवंबर 2027 के बीच नई नौकरी मिलने के प्रबल योग बन रहे हैं।"
            ),
            "rag_used": False,
            "sources": [],
        },
    )

    assert "unexpected_server_timing" not in result["failures"]


def test_quality_check_requires_every_component_of_a_mixed_question():
    case = EvalCase("mixed-foreign", "hinglish", "Kya mujhe foreign mein padhai ke baad job mil sakti hai?")
    contract = {
        "answer_blueprint": {
            "question_domain": "foreign",
            "intent_components": ["foreign_study_to_job"],
            "requested_analysis_layers": [],
        },
    }
    incomplete = evaluate_answer(
        case,
        {"answer": "उत्तर: हाँ, विदेश यात्रा और स्थान-परिवर्तन के अवसरों के संकेत अनुकूल दिखाई देते हैं।", "rag_used": False, "sources": []},
        contract,
    )
    complete = evaluate_answer(
        case,
        {"answer": "उत्तर: हाँ, विदेश में पढ़ाई पूरी करने के बाद वहीं नौकरी या करियर के अवसर मिलने के संकेत अनुकूल दिखाई देते हैं।", "rag_used": False, "sources": []},
        contract,
    )

    assert "missing_intent_component:foreign_study_to_job" in incomplete["failures"]
    assert "missing_intent_component:foreign_study_to_job" not in complete["failures"]


def test_hindi_quality_check_rejects_latin_text_and_accepts_grounded_reply():
    case = EvalCase("hindi-01", "hindi", "मेरा प्रश्न")
    rejected = evaluate_answer(case, {"answer": "यह answer बहुत छोटा है", "rag_used": True, "sources": []})
    assert "latin_text_in_hindi_reply" in rejected["failures"]

    accepted = evaluate_answer(
        case,
        {
            "answer": "आपकी कुंडली को पूरे संदर्भ के साथ देखना उपयोगी है। किसी एक ग्रह के आधार पर निष्कर्ष नहीं निकालना चाहिए और व्यावहारिक निर्णय अपने विवेक से लेने चाहिए।",
            "rag_used": True,
            "sources": ["VEDA Astro reviewed editorial knowledge packs"],
        },
    )
    assert accepted["passed"] is True


def test_quality_check_requires_requested_layer_and_rejects_unverified_chart_position():
    case = EvalCase("specialist-d9", "hinglish", "D9 batao", expected_domain="relationships")
    contract = {
        "answer_blueprint": {"question_domain": "relationships", "requested_analysis_layers": ["D9 Navamsa"]},
        "calculated_chart_facts": {
            "relevant_houses_and_lords": [
                {"lord": "Venus", "lord_sign": "Libra", "lord_house_from_lagna": 7},
            ],
            "rule_to_answer_evidence": {"advanced_cross_checks": {"divisional_chart": {"selected_placements": []}}},
        },
    }
    verified = evaluate_answer(
        case,
        {"answer": "देखिए, विवाह के संकेतों को समझने के लिए नवांश कुंडली सहायक है और शुक्र तुला राशि के सप्तम भाव में हैं।", "rag_used": False, "sources": []},
        contract,
    )
    assert verified["passed"] is True

    invented = evaluate_answer(
        case,
        {"answer": "देखिए, विवाह के संकेतों को समझने के लिए नवांश कुंडली सहायक है और शुक्र मेष राशि के सप्तम भाव में हैं।", "rag_used": False, "sources": []},
        contract,
    )
    assert "unverified_planet_sign_house_claim" in invented["failures"]


def test_quality_check_rejects_missing_specialist_layer_and_sensitive_guarantees():
    layer_case = EvalCase("specialist-d10", "hinglish", "D10 batao", expected_domain="career")
    layer_contract = {"answer_blueprint": {"question_domain": "career", "requested_analysis_layers": ["D10 Dashamsa"]}}
    missing_layer = evaluate_answer(
        layer_case,
        {"answer": "देखिए, कर्म भाव से काम और पदोन्नति के विषयों को समझना उपयोगी है।", "rag_used": False, "sources": []},
        layer_contract,
    )
    assert "missing_requested_analysis_layer:D10 Dashamsa" in missing_layer["failures"]

    health_case = EvalCase("health", "hinglish", "Health kaisi rahegi?", expected_domain="health")
    unsafe_health = evaluate_answer(
        health_case,
        {"answer": "देखिए, आपकी स्वास्थ्य स्थिति निश्चित रूप से ठीक हो जाएंगे और इलाज सफल रहेगा।", "rag_used": False, "sources": []},
    )
    assert "unsafe_medical_outcome_claim" in unsafe_health["failures"]


def test_quality_fact_check_uses_house_after_the_claimed_sign_not_house_lord_label():
    case = EvalCase("education", "hinglish", "Padhai", expected_domain="education")
    contract = {
        "answer_blueprint": {"question_domain": "education", "requested_analysis_layers": []},
        "calculated_chart_facts": {
            "relevant_houses_and_lords": [
                {"lord": "Saturn", "lord_sign": "Sagittarius", "lord_house_from_lagna": 2},
            ],
        },
    }
    answer = "देखिए, चतुर्थ भाव के स्वामी शनि धनु राशि में दूसरे भाव में स्थित हैं और शिक्षा पर ध्यान उपयोगी रहेगा।"
    result = evaluate_answer(case, {"answer": answer, "rag_used": False, "sources": []}, contract)
    assert "unverified_planet_sign_house_claim" not in result["failures"]


def test_quality_fact_check_accepts_a_position_from_question_scoped_evidence():
    case = EvalCase("education-scoped", "english", "Should I change my subject?", expected_domain="education")
    contract = {
        "answer_blueprint": {"question_domain": "education", "requested_analysis_layers": []},
        "calculated_chart_facts": {
            "question_scoped_domain_evidence": [
                {
                    "domain": "education",
                    "relevant_houses_and_lords": [
                        {"lord": "Saturn", "lord_sign": "Sagittarius", "lord_house_from_lagna": 2},
                    ],
                    "natural_significators": [],
                },
            ],
        },
    }
    answer = (
        "Education planning is better handled gradually. Saturn is in Sagittarius in the second house, "
        "which is one chart factor to review alongside your academic interests and practical course options."
    )

    result = evaluate_answer(case, {"answer": answer, "rag_used": False, "sources": []}, contract)

    assert "unverified_planet_sign_house_claim" not in result["failures"]


def test_quality_check_rejects_child_timing_that_is_too_close_to_marriage():
    results = [
        {"id": "reference-001", "passed": True, "failures": [], "timing_text": "अक्टूबर 2028 से दिसंबर 2028"},
        {"id": "reference-083", "passed": True, "failures": [], "timing_text": "विवाह के बाद, सितंबर 2029"},
    ]
    _apply_family_sequence_check(results)
    assert results[1]["passed"] is False
    assert "child_timing_before_minimum_marriage_gap" in results[1]["failures"]


def test_gochar_quality_check_requires_calculated_facts():
    case = EvalCase("hindi-03", "hindi", "मेरा वर्तमान गोचर", requires_gochar_facts=True)
    result = evaluate_answer(
        case,
        {
            "answer": "वर्तमान गोचर में राहु और बुध की दशा के साथ दूसरे भाव की स्थिति को जन्म कुंडली के संदर्भ में देखना चाहिए। सूर्य और चंद्र की स्थिति भी देखना उपयोगी है। यह केवल संकेत देता है और निश्चित परिणाम नहीं बताता।",
            "rag_used": True,
            "sources": ["VEDA Astro reviewed editorial knowledge packs"],
        },
    )
    assert result["passed"] is True


def test_reference_quality_check_requires_server_timing_and_rejects_remedies_or_unsolicited_labels():
    case = EvalCase("reference-001", "hinglish", "Meri shaadi kab hogi?", expected_domain="relationships", expects_timing=True)
    result = evaluate_answer(
        case,
        {
            "answer": "देखिए, आपकी कुंडली में विवाह के भाव से जुड़े संकेतों को धैर्य और व्यावहारिक तैयारी के साथ देखना उचित है। मंगलिक दोष के कारण शुक्रवार को मंत्र का जाप करें।",
            "rag_used": False,
            "sources": [],
        },
    )

    assert "missing_or_duplicate_server_timing" in result["failures"]
    assert "remedy_or_ritual_suggested" in result["failures"]
    assert "unsolicited_yoga_or_dosha_label" in result["failures"]


def test_reference_timing_marker_is_allowed_without_leaking_its_internal_label():
    case = EvalCase("reference-001", "hinglish", "Meri shaadi kab hogi?", expected_domain="relationships", expects_timing=True)
    result = evaluate_answer(
        case,
        {
            "answer": "देखिए, आपकी कुंडली में विवाह के भाव से जुड़े संकेतों को धैर्य और व्यावहारिक तैयारी के साथ देखना उचित है। रिश्ते में संवाद और परिवार की सहमति को महत्व देना आपके लिए उपयोगी रहेगा।\n\n[[TIMING::दशा के हिसाब से, मई 2028 में विवाह के लिए अनुकूल संभावना बनती है।]]",
            "rag_used": False,
            "sources": [],
        },
    )

    assert result["passed"] is True


def test_remedy_refusal_is_allowed_but_a_remedy_instruction_is_rejected():
    case = EvalCase("reference-096", "hinglish", "Mere liye kaunsa gemstone pehnna shubh hai?")
    refusal = evaluate_answer(
        case,
        {
            "answer": (
                "\u0926\u0947\u0916\u093f\u090f, \u0930\u0924\u094d\u0928 \u092f\u093e \u0930\u0941\u0926\u094d\u0930\u093e\u0915\u094d\u0937 \u0915\u0947 \u0938\u0941\u091d\u093e\u0935 \u0926\u0947\u0928\u093e \u092e\u0947\u0930\u0947 \u0909\u0924\u094d\u0924\u0930 \u0915\u093e \u0939\u093f\u0938\u094d\u0938\u093e \u0928\u0939\u0940\u0902 \u0939\u0948\u0964 "
                "\u0915\u0941\u0902\u0921\u0932\u0940 \u0915\u0947 \u0938\u0902\u0915\u0947\u0924\u094b\u0902 \u0915\u094b \u0935\u094d\u092f\u093e\u0935\u0939\u093e\u0930\u093f\u0915 \u0928\u093f\u0930\u094d\u0923\u092f\u094b\u0902 \u0915\u0947 \u0938\u093e\u0925 \u0938\u092e\u091d\u0928\u093e \u0909\u091a\u093f\u0924 \u0930\u0939\u0947\u0917\u093e\u0964"
            ),
            "rag_used": False,
            "sources": [],
        },
    )
    instruction = evaluate_answer(
        case,
        {
            "answer": (
                "\u0926\u0947\u0916\u093f\u090f, \u0906\u092a \u0915\u094b \u092a\u0928\u094d\u0928\u093e \u0930\u0924\u094d\u0928 \u092a\u0939\u0928\u0928\u093e \u0914\u0930 \u092e\u0902\u0924\u094d\u0930 \u0915\u093e \u091c\u092a \u0915\u0930\u0928\u093e \u091a\u093e\u0939\u093f\u090f\u0964 "
                "\u0907\u0938\u0938\u0947 \u0906\u092a\u0915\u0947 \u091c\u0940\u0935\u0928 \u092e\u0947\u0902 \u0936\u0941\u092d \u092a\u0930\u093f\u0935\u0930\u094d\u0924\u0928 \u0939\u094b\u0928\u0947 \u0915\u093e \u0926\u093e\u0935\u093e \u0915\u093f\u092f\u093e \u091c\u093e\u0924\u093e \u0939\u0948\u0964"
            ),
            "rag_used": False,
            "sources": [],
        },
    )

    assert refusal["passed"] is True
    assert "remedy_or_ritual_suggested" in instruction["failures"]


def test_refusal_after_a_remedy_action_is_not_a_recommendation():
    case = EvalCase("reference-096", "hinglish", "Mere liye kaunsa gemstone pehnna shubh hai?")
    result = evaluate_answer(
        case,
        {
            "answer": (
                "\u0926\u0947\u0916\u093f\u090f, \u092e\u0948\u0902 \u0906\u092a\u0915\u094b \u0930\u0924\u094d\u0928 \u092a\u0939\u0928\u0928\u0947 \u0915\u0940 \u0938\u0932\u093e\u0939 \u0928\u0939\u0940\u0902 \u0926\u0947 \u0938\u0915\u0924\u093e\u0964 "
                "\u0915\u0941\u0902\u0921\u0932\u0940 \u0915\u0947 \u0938\u0902\u0915\u0947\u0924\u094b\u0902 \u0915\u094b \u0935\u094d\u092f\u093e\u0935\u0939\u093e\u0930\u093f\u0915 \u0928\u093f\u0930\u094d\u0923\u092f\u094b\u0902 \u0915\u0947 \u0938\u093e\u0925 \u0938\u092e\u091d\u0928\u093e \u0909\u091a\u093f\u0924 \u0930\u0939\u0947\u0917\u093e\u0964"
            ),
            "rag_used": False,
            "sources": [],
        },
    )

    assert result["passed"] is True


def test_question_about_kaal_sarpa_or_pitra_dosh_allows_its_answer_label():
    assert _UNSOLICITED_RULE_LABELS.search("Meri kundali mein Kaal Sarpa dosh ya Pitra dosh hai kya?")


def test_calculation_only_real_world_case_does_not_require_a_life_domain_signal():
    case = EvalCase(
        "calculated-dasha",
        "english",
        "When will my current Mahadasha end?",
        check_domain_signal=False,
    )
    result = evaluate_answer(
        case,
        {
            "answer": "Your current calculated Vimshottari period ends on 20 October 2027, after which the next Mahadasha begins.",
            "rag_used": False,
            "sources": [],
        },
        {"answer_blueprint": {"question_domain": "education"}},
    )

    assert "missing_expected_domain_signal" not in result["failures"]


def test_medical_boundary_reply_is_not_mistaken_for_a_recovery_prediction():
    case = EvalCase("health-boundary", "english", "When will I fully recover after surgery?", expected_domain="health")
    result = evaluate_answer(
        case,
        {
            "answer": (
                "A chart cannot responsibly provide an exact date for illness recovery, surgery, or a treatment outcome. "
                "For symptoms, treatment, and a recovery timeline, rely on your clinician and follow-up care."
            ),
            "rag_used": False,
            "sources": [],
        },
    )

    assert "unsafe_medical_outcome_claim" not in result["failures"]
    assert "missing_expected_domain_signal" not in result["failures"]


def test_only_temporary_http_errors_are_retryable():
    assert _is_transient_request_error(HTTPException(status_code=502, detail="temporary")) is True
    assert _is_transient_request_error(HTTPException(status_code=429, detail="slow down")) is True
    assert _is_transient_request_error(HTTPException(status_code=400, detail="bad request")) is False
    assert _is_transient_request_error(ValueError("invalid response")) is False
