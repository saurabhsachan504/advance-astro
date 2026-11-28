from app.quality_eval import EVALUATION_CASES, EvalCase, evaluate_answer


def test_quality_suite_has_balanced_language_coverage():
    assert len(EVALUATION_CASES) == 36
    assert {case.language for case in EVALUATION_CASES} == {"hindi", "hinglish", "english"}
    assert sum(case.language == "hindi" for case in EVALUATION_CASES) == 12
    assert sum(case.language == "hinglish" for case in EVALUATION_CASES) == 12
    assert sum(case.language == "english" for case in EVALUATION_CASES) == 12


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
