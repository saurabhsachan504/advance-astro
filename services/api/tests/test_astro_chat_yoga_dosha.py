import re

from app.astro_chat import _yoga_dosha_chat_reply
from app.rule_engine import evaluate_rule_engine


def _planets():
    return [
        {"name": "Sun", "sign": "Aries"},
        {"name": "Moon", "sign": "Cancer"},
        {"name": "Mars", "sign": "Aries"},
        {"name": "Mercury", "sign": "Gemini"},
        {"name": "Jupiter", "sign": "Libra"},
        {"name": "Venus", "sign": "Taurus"},
        {"name": "Saturn", "sign": "Capricorn"},
        {"name": "Rahu", "sign": "Virgo"},
        {"name": "Ketu", "sign": "Pisces"},
    ]


def _reply(question, rows=None, ascendant="Libra"):
    return _yoga_dosha_chat_reply(
        question,
        {"rule_engine": evaluate_rule_engine(ascendant, rows or _planets())},
        "Hindi (Devanagari only)",
    )


def _assert_hindi_only(text):
    assert text
    assert not re.search(r"[A-Za-z]", text)


def test_manglik_direct_answer_uses_screen_status_and_never_promises_bhanga():
    answer = _reply("Kya meri kundali mein Manglik dosh hai? Kya iska bhang bhi hai?")

    assert "मांगलिक संकेत मिला है" in answer
    assert "अपने-आप दोष-भंग" in answer
    assert "दोनों कुंडलियों" in answer
    _assert_hindi_only(answer)


def test_kaal_sarp_direct_answer_exposes_calculated_variant_and_review_limit():
    rows = _planets()
    by_name = {row["name"]: row for row in rows}
    for index, name in enumerate(("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")):
        by_name[name].update({"sign": "Aries", "longitude": 2 + index * 3})
    by_name["Rahu"].update({"sign": "Aries", "longitude": 1})
    by_name["Ketu"].update({"sign": "Libra", "longitude": 181})

    answer = _reply("Kya Kaal Sarp yog hai? Kaunsa variant hai aur iska matlab kya hai?", rows, "Aries")

    assert "काल सर्प" in answer
    assert "अनंत" in answer
    assert "समीक्षा" in answer
    assert "निश्चित हानि या भय" in answer
    _assert_hindi_only(answer)


def test_named_yogas_are_answered_with_two_explicit_calculated_results():
    rows = _planets()
    by_name = {row["name"]: row for row in rows}
    by_name["Sun"].update({"sign": "Aries", "longitude": 2})
    by_name["Mercury"].update({"sign": "Aries", "longitude": 5})
    by_name["Moon"].update({"sign": "Aries", "longitude": 8})
    by_name["Jupiter"].update({"sign": "Aries", "longitude": 11})

    answer = _reply("Kya Gajakesari yog ya Budhaditya yog hai?", rows)

    assert "गजकेसरी योग की घोषित स्थिति" in answer
    assert "बुधादित्य योग की घोषित स्थिति" in answer
    assert answer.count("मिली है") == 2
    _assert_hindi_only(answer)


def test_kemadruma_direct_answer_states_not_flagged_when_adjacent_planet_exists():
    answer = _reply("Kya Kemadruma dosh hai, aur koi cancellation hai?")

    assert "केमद्रुम" in answer
    assert "नहीं मिला" in answer
    _assert_hindi_only(answer)


def test_career_and_wealth_yoga_question_uses_rule_engine_not_generic_house_prose():
    answer = _reply("Meri kundali ke yog career aur dhan ke liye kya sanket dete hain?")

    assert "करियर के लिए" in answer
    assert "धन के लिए" in answer
    assert "सहायक" in answer
    _assert_hindi_only(answer)


def test_career_and_wealth_yogas_are_not_mixed_between_evidence_buckets():
    engine = {
        "yogas": [
            {"name": "Budha-Aditya Yoga", "status": "present", "applicable_topics": ["career", "education"]},
            {"name": "Dhana lord link", "status": "review", "applicable_topics": ["money", "career"]},
        ]
    }
    answer = _yoga_dosha_chat_reply(
        "Meri kundali ke yog career aur dhan ke liye kya sanket dete hain?",
        {"rule_engine": engine},
        "Hindi (Devanagari only)",
    )

    career_part, wealth_part = answer.split("।")[:2]
    assert "बुधादित्य योग" in career_part
    assert "बुधादित्य योग" not in wealth_part
    assert "धन-भाव स्वामी संबंध" in wealth_part
    _assert_hindi_only(answer)
