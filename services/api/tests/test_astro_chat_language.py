from app.astro_chat import _contains_devanagari, _english_fallback, _retrieval_query


def test_roman_hinglish_retrieval_query_has_canonical_topics():
    expanded = _retrieval_query("mera current gochar kundli aur dasha ke sath kaise dekhen?")

    assert "gochar transit timing" in expanded
    assert "birth chart lagna houses" in expanded
    assert "vimshottari dasha timing" in expanded


def test_english_retrieval_query_is_not_rewritten():
    question = "How should I understand my current transits and dasha?"
    assert _retrieval_query(question) == question


def test_english_fallback_never_contains_hindi_script():
    assert not _contains_devanagari(_english_fallback())
