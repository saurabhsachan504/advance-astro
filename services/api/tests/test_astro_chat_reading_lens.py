from app.astro_chat import _verified_reading_lens


def _chart_context():
    return {
        "ascendant": {"sign": "Libra", "nakshatra": "Swati"},
        "planets": [
            {"name": "Sun", "sign": "Scorpio", "nakshatra": "Anuradha"},
            {"name": "Moon", "sign": "Virgo", "nakshatra": "Hasta"},
            {"name": "Mercury", "sign": "Libra", "nakshatra": "Swati"},
            {"name": "Venus", "sign": "Cancer", "nakshatra": "Pushya"},
            {"name": "Mars", "sign": "Cancer", "nakshatra": "Ashlesha"},
            {"name": "Jupiter", "sign": "Leo", "nakshatra": "Magha"},
            {"name": "Saturn", "sign": "Pisces", "nakshatra": "Uttara Bhadrapada"},
            {"name": "Rahu", "sign": "Virgo", "nakshatra": "Hasta"},
            {"name": "Ketu", "sign": "Pisces", "nakshatra": "Uttara Bhadrapada"},
        ],
        "current_vimshottari_period": {"lord": "Rahu", "antardasha_lord": "Mercury"},
    }


def test_career_reading_lens_has_relevant_houses_lords_and_significators():
    lens = _verified_reading_lens("What should I consider before a career change?", _chart_context())

    assert lens["focus"] == "career and work"
    assert [item["house_from_lagna"] for item in lens["relevant_houses_and_lords"]] == [10, 6, 2, 11]
    tenth_house = lens["relevant_houses_and_lords"][0]
    assert tenth_house == {
        "house_from_lagna": 10,
        "sign": "Cancer",
        "lord": "Moon",
        "lord_sign": "Virgo",
        "lord_house_from_lagna": 12,
    }
    assert {item["planet"] for item in lens["natural_significators"]} == {"Sun", "Saturn", "Mercury"}


def test_timing_question_uses_whole_chart_review_without_inventing_a_life_domain():
    lens = _verified_reading_lens("How should I read my dasha and current transit?", _chart_context())

    assert lens["focus"] == "current timing and the whole-chart context"
    assert lens["active_topics"] == ["gochar", "dasha"]
    assert lens["active_timing"]["lord"] == "Rahu"
