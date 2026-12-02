from fastapi import HTTPException

from app.quality_eval import (
    EVALUATION_CASES,
    SMOKE_EVALUATION_CASES,
    EvalCase,
    _UNSOLICITED_RULE_LABELS,
    _is_transient_request_error,
    evaluate_answer,
)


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


def test_only_temporary_http_errors_are_retryable():
    assert _is_transient_request_error(HTTPException(status_code=502, detail="temporary")) is True
    assert _is_transient_request_error(HTTPException(status_code=429, detail="slow down")) is True
    assert _is_transient_request_error(HTTPException(status_code=400, detail="bad request")) is False
    assert _is_transient_request_error(ValueError("invalid response")) is False
