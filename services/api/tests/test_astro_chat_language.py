from app.astro_chat import SYSTEM_PROMPT, _clean_chat_markdown, _contains_devanagari, _english_fallback, _response_language, _retrieval_query


def test_roman_hinglish_retrieval_query_has_canonical_topics():
    question = "mera current gochar kundli aur dasha ke sath kaise dekhen?"
    expanded = _retrieval_query(question)

    assert question in expanded
    assert "gochar transit current planetary movement" in expanded
    assert "birth chart lagna houses" in expanded
    assert "vimshottari dasha mahadasha antardasha" in expanded


def test_devanagari_question_is_expanded_with_matching_topics():
    expanded = _retrieval_query("मेरे करियर और वर्तमान दशा को कैसे समझना चाहिए?")

    assert "career work job business" in expanded
    assert "vimshottari dasha mahadasha antardasha" in expanded


def test_english_retrieval_query_is_not_rewritten():
    question = "How should I understand my current transits and dasha?"
    assert _retrieval_query(question) == question


def test_english_question_with_dasha_term_remains_english():
    assert _response_language("What does my current Vimshottari dasha mean in context?") == "English"


def test_roman_hinglish_question_remains_hindi_response():
    assert _response_language("meri current dasha ka kya matlab hai?").startswith("Hindi")


def test_english_fallback_never_contains_hindi_script():
    assert not _contains_devanagari(_english_fallback())


def test_chat_markdown_is_removed_before_rendering():
    reply = "**Current facts**\n1. `Sun` in Scorpio\n- Review your options"

    assert _clean_chat_markdown(reply) == "Current facts\n\nSun in Scorpio\n\nReview your options"


def test_consultation_style_is_part_of_the_model_contract():
    assert "natural, respectful Pandit ji consultation" in SYSTEM_PROMPT
    assert "calculation report." in SYSTEM_PROMPT
    assert "exact calculation time only when" in SYSTEM_PROMPT
