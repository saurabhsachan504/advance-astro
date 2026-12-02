from app.quality_eval import EVALUATION_CASES, SMOKE_EVALUATION_CASES, EvalCase, evaluate_answer


def test_quality_suite_uses_every_approved_reference_question_and_keeps_smoke_coverage():
    assert len(EVALUATION_CASES) == 100
    assert {case.language for case in EVALUATION_CASES} == {"hinglish"}
    assert sum(case.expects_timing for case in EVALUATION_CASES) == 20
    assert len(SMOKE_EVALUATION_CASES) == 36
    assert {case.language for case in SMOKE_EVALUATION_CASES} == {"hindi", "hinglish", "english"}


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
