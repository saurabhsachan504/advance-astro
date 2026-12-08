from app.knowledge_seed import APPROVED_STARTER_KNOWLEDGE
from app.rag import _candidate_pool_limit, _is_strong_external_source_match, _matches_topics, _rerank, expand_query, infer_topics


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


def test_strong_approved_external_text_can_escape_a_modern_topic_tag_mismatch():
    brihat_jataka = {
        "score": 0.61,
        "topic": "classical chapter wording",
        "citation": {
            "source_type": "public_domain",
            "approval_status": "approved",
            "work_title": "The Brihat Jataka of Varaha Mihira",
        },
    }

    assert _matches_topics(brihat_jataka, ("lagna",)) is False
    assert _is_strong_external_source_match(brihat_jataka, 0.25) is True
    assert _is_strong_external_source_match({**brihat_jataka, "score": 0.29}, 0.25) is False


def test_hindi_topics_are_detected_from_real_devanagari_terms():
    topics = infer_topics("मेरे करियर और वर्तमान दशा के बारे में क्या संकेत हैं?")

    assert {"career", "dasha"}.issubset(topics)


def test_query_expansion_preserves_the_original_question():
    question = "मेरे विवाह और दशा को साथ में कैसे समझना चाहिए?"

    expanded = expand_query(question)

    assert question in expanded
    assert "marriage relationship partnership" in expanded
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


def test_curated_practitioner_packs_cover_the_rule_engine_reading_domains():
    curated = [
        record for record in APPROVED_STARTER_KNOWLEDGE
        if record["source"] == "VEDA Astro curated practitioner knowledge packs"
    ]

    assert len(curated) == 46
    corpus = "\n".join(str(record["topic"]) for record in curated)
    for expected_topic in (
        "marriage", "career", "children", "dasha", "varga", "kp",
        "education", "foreign", "property", "family", "health", "wealth",
        "jaimini", "ashtakavarga", "muhurat",
    ):
        assert expected_topic in corpus
    assert all(record["language"] == "bilingual" for record in curated)


def test_extended_topics_route_children_varga_and_kp_without_abbreviation_false_positives():
    assert "children" in infer_topics("Meri santan sukh ke yog kab hain?")
    assert "children" in infer_topics("Bachchon ki health aur career kaisa rahega?")
    assert "wealth" in infer_topics("Kya meri kundali mein crorepati ya ameer banne ke yog hain?")
    assert "wealth" in infer_topics("Meri kundali mein kaun-kaun se Dhana Yog hain?")
    assert "varga" in infer_topics("D9 Navamsa aur D10 ko kaise samjhen?")
    assert "kp" in infer_topics("KP cusp sub-lord ka kya role hai?")
    assert "kp" not in infer_topics("Please keep my career answer practical.")


def test_deep_method_topics_and_all_supported_varga_labels_are_retrievable():
    assert "varga" in infer_topics("D20, D27, D40 aur D60 ko kaise samjhen?")
    assert "varga" in infer_topics("Shashtiamsha D60 ki birth-time sensitivity kya hai?")
    assert "jaimini" in infer_topics("Jaimini Atmakaraka aur Chara Dasha ka kya role hai?")
    assert "ashtakavarga" in infer_topics("Ashtakavarga bindu aur gochar ko kaise dekhen?")
    assert "muhurat" in infer_topics("Shubh muhurat mein panchang kaise use hota hai?")


def test_reference_retrieval_aliases_keep_live_audit_domains_reachable():
    assert "relationships" in infer_topics("Mera jeevan-saathi dikhne mein aur nature mein kaisa hoga?")
    assert "relationships" in infer_topics("Mera jeevansathi kaisa hoga?")
    assert "relationships" in infer_topics("Nadi dosh ya Bhakoot dosh ka kya asar hai?")
    assert "relationships" in infer_topics("Rishta pakka hote-hote kyun toot jaata hai?")
    assert "career" in infer_topics("Office mein boss aur colleagues ke saath relation kaisa rahega?")
    assert "career" in infer_topics("Kya mera interview clear ho jayega?")
    assert "career" in infer_topics("Kya main civil services crack kar paunga?")
    assert "career" in infer_topics("Kya mujhe defence, police ya judiciary mein safalta milegi?")
    assert "wealth" in infer_topics("Meri financial condition kab sudhregi?")
    assert "wealth" in infer_topics("Kya mujhe share market ya trading se profit hoga?")
    assert "wealth" in infer_topics("Kya mujhe paitrik sampatti milegi?")
    assert "wealth" in infer_topics("Meri life ka sabse rich phase kab aayega?")
    assert "wealth" in infer_topics("Financial losses se bachne ke liye kya karun?")
    assert "relationships" in infer_topics("Kya meri kundali mein Manglik dosh hai?")
    assert "career" in infer_topics("Kya meri kundali mein Rajyog hai jo mujhe high position dega?")
    assert "career" in infer_topics("Startup shuru karne ke liye meri kundali kitni strong hai?")
    assert "education" in infer_topics("Mujhe 10th/12th ke baad kaunsi stream leni chahiye?")
    assert "education" in infer_topics("Mera padhai mein mann kyun nahi lagta?")
    assert "foreign" in infer_topics("Kis country mein jaana mere liye lucky rahega?")


def test_retrieval_candidate_pool_keeps_enough_records_for_domain_reranking():
    assert _candidate_pool_limit(4) == 64
    assert _candidate_pool_limit(8) == 96
