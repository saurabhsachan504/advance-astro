from app.rag import _rerank, infer_topics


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
