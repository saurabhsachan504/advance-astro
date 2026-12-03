"""Declared, traceable Ashtakoota tables for the matchmaking endpoint.

The data pack deliberately keeps a single named convention instead of blending
different online calculators.  Direction-dependent rows use bride -> groom,
which is made explicit in every result.  Exception rules are surfaced as review
candidates and never mutate a score or approve a match automatically.
"""

from typing import Any


ASHTAKOOTA_RULE_PACK = {
    "id": "ashtakoota-muhurta-chintamani-declared",
    "version": "2026-12-03",
    "scoring_direction": "bride row -> groom column for direction-dependent Kootas",
    "method_reference": "Declared Muhurta Chintamani-style table pack; see the app provenance URL for the published table transcription and edition references.",
    "method_reference_url": "https://thetelugucalendar.com/marriage-matching/method/",
    "guardrails": [
        "The 36-point total is a component score, not an approval, rejection, or relationship guarantee.",
        "Tradition-specific exceptions are returned as review candidates and never alter the total automatically.",
        "Classical direction is explicit so callers can choose which profile is the groom reference.",
    ],
}

SIGN_LORDS = {
    "Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury", "Cancer": "Moon",
    "Leo": "Sun", "Virgo": "Mercury", "Libra": "Venus", "Scorpio": "Mars",
    "Sagittarius": "Jupiter", "Capricorn": "Saturn", "Aquarius": "Saturn", "Pisces": "Jupiter",
}

VARNA_BY_SIGN = {
    "Cancer": "Brahmin", "Scorpio": "Brahmin", "Pisces": "Brahmin",
    "Aries": "Kshatriya", "Leo": "Kshatriya", "Sagittarius": "Kshatriya",
    "Taurus": "Vaishya", "Virgo": "Vaishya", "Capricorn": "Vaishya",
    "Gemini": "Shudra", "Libra": "Shudra", "Aquarius": "Shudra",
}
VARNA_RANK = {"Brahmin": 4, "Kshatriya": 3, "Vaishya": 2, "Shudra": 1}

VASHYA_BY_SIGN = {
    "Aries": "Chatushpada", "Taurus": "Chatushpada", "Leo": "Chatushpada", "Sagittarius": "Chatushpada",
    "Gemini": "Dvipada", "Virgo": "Dvipada", "Libra": "Dvipada",
    "Cancer": "Jalachara", "Capricorn": "Jalachara", "Aquarius": "Jalachara", "Pisces": "Jalachara",
    "Scorpio": "Keeta",
}
VASHYA_SCORES = {
    "Dvipada": {"Dvipada": 2.0, "Chatushpada": 0.5, "Jalachara": 0.5, "Keeta": 1.0},
    "Chatushpada": {"Dvipada": 0.5, "Chatushpada": 2.0, "Jalachara": 2.0, "Keeta": 2.0},
    "Jalachara": {"Dvipada": 0.5, "Chatushpada": 2.0, "Jalachara": 2.0, "Keeta": 2.0},
    "Keeta": {"Dvipada": 1.0, "Chatushpada": 2.0, "Jalachara": 2.0, "Keeta": 2.0},
}

YONI_BY_NAKSHATRA = {
    "Ashwini": "Horse", "Shatabhisha": "Horse", "Bharani": "Elephant", "Revati": "Elephant",
    "Krittika": "Sheep", "Pushya": "Sheep", "Rohini": "Serpent", "Mrigashira": "Serpent",
    "Ardra": "Dog", "Mula": "Dog", "Punarvasu": "Cat", "Ashlesha": "Cat",
    "Magha": "Rat", "Purva Phalguni": "Rat", "Uttara Phalguni": "Cow", "Uttara Bhadrapada": "Cow",
    "Hasta": "Buffalo", "Swati": "Buffalo", "Chitra": "Tiger", "Vishakha": "Tiger",
    "Anuradha": "Deer", "Jyeshtha": "Deer", "Purva Ashadha": "Monkey", "Shravana": "Monkey",
    "Uttara Ashadha": "Mongoose", "Dhanishta": "Lion", "Purva Bhadrapada": "Lion",
}
YONI_ORDER = ("Horse", "Elephant", "Sheep", "Serpent", "Dog", "Cat", "Rat", "Cow", "Buffalo", "Tiger", "Deer", "Monkey", "Mongoose", "Lion")
YONI_ROWS = (
    (4, 2, 3, 2, 2, 3, 3, 3, 0, 1, 3, 2, 2, 1),
    (2, 4, 3, 2, 2, 3, 3, 3, 3, 2, 2, 2, 2, 0),
    (3, 3, 4, 3, 2, 3, 1, 3, 3, 1, 3, 0, 3, 1),
    (2, 2, 3, 4, 2, 2, 1, 1, 2, 2, 2, 2, 0, 2),
    (2, 2, 2, 2, 4, 1, 1, 2, 2, 1, 0, 2, 2, 1),
    (2, 2, 3, 2, 1, 4, 0, 2, 2, 1, 2, 2, 2, 2),
    (2, 2, 2, 1, 1, 0, 4, 2, 2, 2, 2, 2, 2, 1),
    (3, 2, 3, 1, 2, 2, 2, 4, 3, 0, 3, 2, 3, 1),
    (0, 3, 3, 2, 2, 2, 2, 3, 4, 1, 2, 2, 2, 3),
    (1, 2, 1, 2, 1, 1, 2, 0, 1, 4, 2, 1, 2, 2),
    (3, 2, 3, 2, 0, 2, 2, 3, 2, 1, 4, 2, 2, 2),
    (2, 3, 0, 2, 2, 2, 2, 2, 2, 1, 2, 4, 2, 3),
    (2, 2, 3, 0, 2, 2, 2, 3, 2, 2, 2, 2, 4, 2),
    (1, 0, 1, 2, 1, 2, 1, 1, 3, 2, 2, 2, 2, 4),
)
YONI_SCORES = {row_name: dict(zip(YONI_ORDER, YONI_ROWS[index])) for index, row_name in enumerate(YONI_ORDER)}

PLANETARY_FRIENDS = {
    "Sun": {"Moon", "Mars", "Jupiter"}, "Moon": {"Sun", "Mercury"},
    "Mars": {"Sun", "Moon", "Jupiter"}, "Mercury": {"Sun", "Venus"},
    "Jupiter": {"Sun", "Moon", "Mars"}, "Venus": {"Mercury", "Saturn"}, "Saturn": {"Mercury", "Venus"},
}
PLANETARY_ENEMIES = {
    "Sun": {"Venus", "Saturn"}, "Moon": set(), "Mars": {"Mercury"},
    "Mercury": {"Moon"}, "Jupiter": {"Mercury", "Venus"}, "Venus": {"Sun", "Moon"},
    "Saturn": {"Sun", "Moon", "Mars"},
}
GRAHA_MAITRI_SCORES = {
    "Sun": {"Sun": 5.0, "Moon": 5.0, "Mars": 5.0, "Mercury": 4.0, "Jupiter": 5.0, "Venus": 0.0, "Saturn": 0.0},
    "Moon": {"Sun": 5.0, "Moon": 5.0, "Mars": 4.0, "Mercury": 1.0, "Jupiter": 4.0, "Venus": 0.5, "Saturn": 0.5},
    "Mars": {"Sun": 5.0, "Moon": 4.0, "Mars": 5.0, "Mercury": 0.5, "Jupiter": 5.0, "Venus": 3.0, "Saturn": 0.5},
    "Mercury": {"Sun": 4.0, "Moon": 1.0, "Mars": 0.5, "Mercury": 5.0, "Jupiter": 0.5, "Venus": 5.0, "Saturn": 4.0},
    "Jupiter": {"Sun": 5.0, "Moon": 4.0, "Mars": 5.0, "Mercury": 0.5, "Jupiter": 5.0, "Venus": 0.5, "Saturn": 3.0},
    "Venus": {"Sun": 0.0, "Moon": 0.5, "Mars": 3.0, "Mercury": 5.0, "Jupiter": 0.5, "Venus": 5.0, "Saturn": 5.0},
    "Saturn": {"Sun": 0.0, "Moon": 0.5, "Mars": 0.5, "Mercury": 4.0, "Jupiter": 3.0, "Venus": 5.0, "Saturn": 5.0},
}

GANA_BY_NAKSHATRA = {
    **{name: "Deva" for name in ("Ashwini", "Mrigashira", "Punarvasu", "Pushya", "Hasta", "Swati", "Anuradha", "Shravana", "Revati")},
    **{name: "Manushya" for name in ("Bharani", "Rohini", "Ardra", "Purva Phalguni", "Uttara Phalguni", "Purva Ashadha", "Uttara Ashadha", "Purva Bhadrapada", "Uttara Bhadrapada")},
    **{name: "Rakshasa" for name in ("Krittika", "Ashlesha", "Magha", "Chitra", "Vishakha", "Jyeshtha", "Mula", "Dhanishta", "Shatabhisha")},
}
GANA_SCORES = {
    "Deva": {"Deva": 6.0, "Manushya": 5.0, "Rakshasa": 1.0},
    "Manushya": {"Deva": 6.0, "Manushya": 6.0, "Rakshasa": 0.0},
    "Rakshasa": {"Deva": 0.0, "Manushya": 0.0, "Rakshasa": 6.0},
}
NADI_BY_NAKSHATRA = {
    **{name: "Adi" for name in ("Ashwini", "Ardra", "Punarvasu", "Uttara Phalguni", "Hasta", "Jyeshtha", "Mula", "Shatabhisha", "Purva Bhadrapada")},
    **{name: "Madhya" for name in ("Bharani", "Mrigashira", "Pushya", "Purva Phalguni", "Chitra", "Anuradha", "Purva Ashadha", "Dhanishta", "Uttara Bhadrapada")},
    **{name: "Antya" for name in ("Krittika", "Rohini", "Ashlesha", "Magha", "Swati", "Vishakha", "Uttara Ashadha", "Shravana", "Revati")},
}


def natural_relation(first: str, second: str) -> str:
    """Return first planet's declared natural relation to second."""
    if first == second:
        return "same"
    if second in PLANETARY_FRIENDS[first]:
        return "friend"
    if second in PLANETARY_ENEMIES[first]:
        return "enemy"
    return "neutral"


def _mutual_friends(first: str, second: str) -> bool:
    return first == second or (natural_relation(first, second) == "friend" and natural_relation(second, first) == "friend")


def _tara_position(source_nakshatra: int, target_nakshatra: int) -> int:
    return ((target_nakshatra - source_nakshatra) % 27) % 9 + 1


def _kuta(identifier: str, name: str, score: float, maximum: float, evidence: dict[str, Any], rule: str) -> dict[str, Any]:
    return {"id": identifier, "name": name, "score": score, "maximum": maximum, "evidence": evidence, "rule": rule}


def evaluate_classical_ashtakoota(groom: dict[str, Any], bride: dict[str, Any], *, groom_d9_moon_lord: str | None = None, bride_d9_moon_lord: str | None = None) -> dict[str, Any]:
    """Evaluate one declared Ashtakoota table pack with traceable inputs.

    ``groom`` and ``bride`` must contain ``sign`` (0..11), ``nakshatra``
    (0..26), ``sign_name``, ``nakshatra_name`` and ``pada`` (1..4).
    """
    groom_sign, bride_sign = str(groom["sign_name"]), str(bride["sign_name"])
    groom_star, bride_star = str(groom["nakshatra_name"]), str(bride["nakshatra_name"])
    groom_lord, bride_lord = SIGN_LORDS[groom_sign], SIGN_LORDS[bride_sign]

    groom_varna, bride_varna = VARNA_BY_SIGN[groom_sign], VARNA_BY_SIGN[bride_sign]
    varna_score = 1.0 if VARNA_RANK[groom_varna] >= VARNA_RANK[bride_varna] else 0.0

    groom_vashya, bride_vashya = VASHYA_BY_SIGN[groom_sign], VASHYA_BY_SIGN[bride_sign]
    vashya_score = VASHYA_SCORES[bride_vashya][groom_vashya]

    bride_to_groom_tara = _tara_position(int(bride["nakshatra"]), int(groom["nakshatra"]))
    groom_to_bride_tara = _tara_position(int(groom["nakshatra"]), int(bride["nakshatra"]))
    tara_score = (1.5 if bride_to_groom_tara not in {3, 5, 7} else 0.0) + (1.5 if groom_to_bride_tara not in {3, 5, 7} else 0.0)

    groom_yoni, bride_yoni = YONI_BY_NAKSHATRA[groom_star], YONI_BY_NAKSHATRA[bride_star]
    yoni_score = float(YONI_SCORES[bride_yoni][groom_yoni])

    maitri_score = GRAHA_MAITRI_SCORES[bride_lord][groom_lord]
    groom_gana, bride_gana = GANA_BY_NAKSHATRA[groom_star], GANA_BY_NAKSHATRA[bride_star]
    gana_score = GANA_SCORES[bride_gana][groom_gana]

    sign_distance = (int(groom["sign"]) - int(bride["sign"])) % 12 + 1
    bhakoot_dosha = sign_distance in {2, 5, 6, 8, 9, 12}
    bhakoot_score = 0.0 if bhakoot_dosha else 7.0
    groom_nadi, bride_nadi = NADI_BY_NAKSHATRA[groom_star], NADI_BY_NAKSHATRA[bride_star]
    nadi_dosha = groom_nadi == bride_nadi
    nadi_score = 0.0 if nadi_dosha else 8.0

    kutas = [
        _kuta("varna", "Varna", varna_score, 1.0, {"groom_varna": groom_varna, "bride_varna": bride_varna}, "Groom varna must be equal to or higher than bride varna in this declared directional table."),
        _kuta("vashya", "Vashya", vashya_score, 2.0, {"groom_vashya": groom_vashya, "bride_vashya": bride_vashya}, "Declared bride-row/groom-column Vashya class table."),
        _kuta("tara", "Tara", tara_score, 3.0, {"bride_to_groom_tara": bride_to_groom_tara, "groom_to_bride_tara": groom_to_bride_tara, "unfavourable_taras": [3, 5, 7]}, "Each favourable direction contributes 1.5 points."),
        _kuta("yoni", "Yoni", yoni_score, 4.0, {"groom_yoni": groom_yoni, "bride_yoni": bride_yoni}, "Declared 14-by-14 Yoni table."),
        _kuta("graha_maitri", "Graha Maitri", maitri_score, 5.0, {"groom_moon_sign_lord": groom_lord, "bride_moon_sign_lord": bride_lord, "groom_to_bride_relation": natural_relation(groom_lord, bride_lord), "bride_to_groom_relation": natural_relation(bride_lord, groom_lord)}, "Declared natural-friendship table for Moon-sign lords."),
        _kuta("gana", "Gana", gana_score, 6.0, {"groom_gana": groom_gana, "bride_gana": bride_gana}, "Declared bride-row/groom-column Gana table."),
        _kuta("bhakoot", "Bhakoot", bhakoot_score, 7.0, {"moon_sign_distance": sign_distance, "dosha_pattern": "2/12, 5/9 or 6/8" if bhakoot_dosha else "not in configured dosha pattern"}, "Zero only for declared 2/12, 5/9 and 6/8 Moon-sign relations."),
        _kuta("nadi", "Nadi", nadi_score, 8.0, {"groom_nadi": groom_nadi, "bride_nadi": bride_nadi, "same_nadi": nadi_dosha}, "Same declared Nadi group scores zero; different groups score eight."),
    ]
    exceptions: list[dict[str, Any]] = []
    if bhakoot_dosha and not nadi_dosha and _mutual_friends(groom_lord, bride_lord):
        exceptions.append({"id": "bhakoot-same-lord-or-mutual-friends", "for": "bhakoot", "status": "review-candidate", "condition": "Bhakoot pattern is present, Nadi pattern is absent, and Moon-sign lords are the same or mutual friends.", "effect": "Traditional parihara candidate only; total remains unchanged until a practitioner applies the selected tradition."})
    if nadi_dosha:
        same_rasi_different_star = groom_sign == bride_sign and groom_star != bride_star
        same_star_different_rasi = groom_star == bride_star and groom_sign != bride_sign
        same_star_rasi_different_pada = groom_star == bride_star and groom_sign == bride_sign and int(groom["pada"]) != int(bride["pada"])
        if same_rasi_different_star or same_star_different_rasi or same_star_rasi_different_pada:
            exceptions.append({"id": "nadi-declared-same-star-rasi-pada-review", "for": "nadi", "status": "review-candidate", "condition": "A declared same-rasi/nakshatra/pada exception pattern is present.", "evidence": {"same_rasi_different_star": same_rasi_different_star, "same_star_different_rasi": same_star_different_rasi, "same_star_rasi_different_pada": same_star_rasi_different_pada}, "effect": "Review candidate only; Nadi score is not auto-changed."})
    if gana_score < 6 and groom_d9_moon_lord and bride_d9_moon_lord and _mutual_friends(groom_lord, bride_lord) and _mutual_friends(groom_d9_moon_lord, bride_d9_moon_lord):
        exceptions.append({"id": "gana-rasi-navamsa-lord-friendship", "for": "gana", "status": "review-candidate", "condition": "Gana score is reduced while both Moon-sign-lord and D9-Moon-sign-lord pairs are declared mutual friends.", "effect": "Traditional review candidate only; Gana score is not auto-changed."})
    return {
        "rule_pack": ASHTAKOOTA_RULE_PACK,
        "score": sum(item["score"] for item in kutas),
        "maximum": 36.0,
        "kutas": kutas,
        "exception_candidates": exceptions,
        "inputs": {"groom": {"moon_sign": groom_sign, "moon_nakshatra": groom_star, "moon_pada": groom["pada"]}, "bride": {"moon_sign": bride_sign, "moon_nakshatra": bride_star, "moon_pada": bride["pada"]}},
    }
