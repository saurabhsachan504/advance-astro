from app.rag import _matches_topics, _rerank, infer_topics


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
