from app.rag import _matches_topics, _rerank, expand_query, infer_topics


def test_infer_topics_covers_english_hinglish_and_hindi_domains():
    assert {"gochar", "dasha"}.issubset(infer_topics("mera current gochar aur dasha kaise dekhen?"))
    assert "relationships" in infer_topics("What can a chart say about marriage?")
    assert "career" in infer_topics("मेरे करियर के बारे में क्या संकेत हैं?")


def test_reranking_prefers_matching_editorial_topic():
    records = [
        {"score": 0.70, "topic": "wealth money finance", "section": "Money", "text": "Money guidance"},
        {"score": 0.62, "topic": "gochar transits", "section": "Gochar", "text": "Transit and dasha context"},
    ]

    ranked = _rerank("current gochar transit and dasha", records, ("gochar", "dasha"))

    assert ranked[0]["section"] == "Gochar"


def test_career_query_excludes_unrelated_marriage_timing_pack():
    career_topics = infer_topics("career decision during my dasha and transits")
    marriage_timing = {"section": "Marriage: timing with care", "topic": "marriage dasha"}
    career_method = {"section": "Career: chart method", "topic": "career work"}

    assert _matches_topics(marriage_timing, career_topics) is False
    assert _matches_topics(career_method, career_topics) is True


def test_general_timing_query_excludes_life_domain_packs():
    timing_topics = infer_topics("How should I read my current transits together with my dasha?")
    marriage_timing = {"section": "Marriage: timing with care", "topic": "marriage dasha"}
    gochar_method = {"section": "Gochar: reading a transit", "topic": "gochar transit dasha"}

    assert _matches_topics(marriage_timing, timing_topics) is False
    assert _matches_topics(gochar_method, timing_topics) is True


def test_hindi_topics_are_detected_from_real_devanagari_terms():
    topics = infer_topics("मेरे करियर और वर्तमान दशा के बारे में क्या संकेत हैं?")

    assert {"career", "dasha"}.issubset(topics)


def test_query_expansion_preserves_the_original_question():
    question = "मेरे विवाह और दशा को साथ में कैसे समझना चाहिए?"

    expanded = expand_query(question)

    assert question in expanded
    assert "marriage relationship family" in expanded
    assert "vimshottari dasha mahadasha antardasha" in expanded


def test_multilingual_reranking_prefers_matching_hindi_topic():
    records = [
        {
            "score": 0.69,
            "topic": "wealth money finance",
            "section": "धन और निवेश",
            "text": "धन से जुड़े निर्णयों में व्यावहारिक जाँच आवश्यक है।",
            "language": "hi",
        },
        {
            "score": 0.63,
            "topic": "career work",
            "section": "करियर: कुंडली की पद्धति",
            "text": "करियर के प्रश्न में कर्म भाव और दशा को संदर्भ के साथ देखें।",
            "language": "hi",
        },
    ]

    ranked = _rerank("मेरे करियर और दशा के बारे में क्या संकेत हैं?", records, ("career", "dasha"))

    assert ranked[0]["section"] == "करियर: कुंडली की पद्धति"
