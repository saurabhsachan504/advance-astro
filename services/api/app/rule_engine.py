"""Transparent, additive Parashari-style screening rules for chart interpretation.

This is intentionally a review layer, not an event-prediction system.  Every
result carries its observed condition and any tradition-dependent exception so
the chat and UI never present a rule as a guaranteed outcome.
"""

from __future__ import annotations

from typing import Any

CLASSICAL_PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
SIGNS = ("Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces")
SIGN_LORDS = {
    "Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury", "Cancer": "Moon",
    "Leo": "Sun", "Virgo": "Mercury", "Libra": "Venus", "Scorpio": "Mars",
    "Sagittarius": "Jupiter", "Capricorn": "Saturn", "Aquarius": "Saturn", "Pisces": "Jupiter",
}
OWN_SIGNS = {
    "Sun": {"Leo"}, "Moon": {"Cancer"}, "Mars": {"Aries", "Scorpio"},
    "Mercury": {"Gemini", "Virgo"}, "Jupiter": {"Sagittarius", "Pisces"},
    "Venus": {"Taurus", "Libra"}, "Saturn": {"Capricorn", "Aquarius"},
}
EXALTATION_SIGNS = {
    "Sun": "Aries", "Moon": "Taurus", "Mars": "Capricorn", "Mercury": "Virgo",
    "Jupiter": "Cancer", "Venus": "Pisces", "Saturn": "Libra",
}
DEBILITATION_SIGNS = {
    "Sun": "Libra", "Moon": "Scorpio", "Mars": "Cancer", "Mercury": "Pisces",
    "Jupiter": "Capricorn", "Venus": "Virgo", "Saturn": "Aries",
}
DOMAIN_RULES = {
    "career": {"label": "career and work", "houses": (2, 6, 10, 11), "significators": ("Sun", "Saturn", "Mercury")},
    "relationships": {"label": "marriage and relationships", "houses": (7,), "significators": ("Venus", "Jupiter")},
    "children": {"label": "children and family growth", "houses": (5,), "significators": ("Jupiter", "Moon")},
    "money": {"label": "money and resources", "houses": (2, 11), "significators": ("Jupiter", "Venus", "Mercury")},
}


def _house_from_sign(ascendant_sign: str, sign: str) -> int:
    return ((SIGNS.index(sign) - SIGNS.index(ascendant_sign)) % 12) + 1


def _relative_house(first_sign: str, second_sign: str) -> int:
    """House occupied by second_sign when first_sign is the first house."""
    return ((SIGNS.index(second_sign) - SIGNS.index(first_sign)) % 12) + 1


def _dignity(planet: str, sign: str) -> tuple[str, int]:
    if planet in EXALTATION_SIGNS and sign == EXALTATION_SIGNS[planet]:
        return "exalted", 20
    if planet in OWN_SIGNS and sign in OWN_SIGNS[planet]:
        return "own sign", 12
    if planet in DEBILITATION_SIGNS and sign == DEBILITATION_SIGNS[planet]:
        return "debilitated", -20
    return "neutral sign", 0


def _strength_band(score: float) -> str:
    if score >= 68:
        return "strong support"
    if score >= 54:
        return "moderate support"
    return "mixed support"


def _planet_strength(planet: str, sign: str, house: int) -> dict[str, Any]:
    dignity, dignity_delta = _dignity(planet, sign)
    house_delta = 8 if house in {1, 4, 7, 10} else 5 if house in {1, 5, 9} else -8 if house in {6, 8, 12} else 0
    score = max(0, min(100, 50 + dignity_delta + house_delta))
    return {
        "planet": planet,
        "sign": sign,
        "house_from_lagna": house,
        "dignity": dignity,
        "score": score,
        "band": _strength_band(score),
        "factors": [f"{planet} is in {sign} ({dignity})", f"{planet} is in house {house} from Lagna"],
    }


def _domain_strengths(ascendant_sign: str, planets: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    summaries: dict[str, dict[str, Any]] = {}
    for key, rule in DOMAIN_RULES.items():
        lords: list[dict[str, Any]] = []
        for house in rule["houses"]:
            sign = SIGNS[(SIGNS.index(ascendant_sign) + house - 1) % 12]
            lord = SIGN_LORDS[sign]
            item = planets.get(lord)
            if not item:
                continue
            detail = _planet_strength(lord, str(item["sign"]), _house_from_sign(ascendant_sign, str(item["sign"])))
            detail.update({"relevant_house": house, "house_sign": sign, "role": f"lord of house {house}"})
            lords.append(detail)
        significators = [
            _planet_strength(name, str(planets[name]["sign"]), _house_from_sign(ascendant_sign, str(planets[name]["sign"])))
            for name in rule["significators"] if name in planets
        ]
        scores = [row["score"] for row in [*lords, *significators]]
        average = round(sum(scores) / len(scores), 1) if scores else 0.0
        summaries[key] = {
            "label": rule["label"],
            "relevant_houses": list(rule["houses"]),
            "house_lords": lords,
            "natural_significators": significators,
            "strength_score": average,
            "strength_band": _strength_band(average),
            "notice": "This is a transparent rule-screen score, not a promise of an event or outcome.",
        }
    return summaries


def evaluate_rule_engine(ascendant_sign: str, planet_rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate fixed, documented chart conditions from signs and whole-sign houses."""
    planets = {str(row["name"]): row for row in planet_rows if row.get("name") and row.get("sign")}
    if ascendant_sign not in SIGNS or not all(name in planets for name in CLASSICAL_PLANETS):
        raise ValueError("Rule engine requires a Lahiri ascendant and all seven classical planets")

    houses = {name: _house_from_sign(ascendant_sign, str(item["sign"])) for name, item in planets.items()}
    moon_jupiter_distance = (houses["Jupiter"] - houses["Moon"]) % 12
    gajakesari_present = moon_jupiter_distance in {0, 3, 6, 9}
    gajakesari_strength = round((
        _planet_strength("Moon", str(planets["Moon"]["sign"]), houses["Moon"])["score"]
        + _planet_strength("Jupiter", str(planets["Jupiter"]["sign"]), houses["Jupiter"])["score"]
    ) / 2, 1)
    kendra_planets = [name for name in CLASSICAL_PLANETS if houses[name] in {1, 4, 7, 10}]

    mars_sign = str(planets["Mars"]["sign"])
    manglik_houses = {1, 4, 7, 8, 12}
    manglik_flagged = houses["Mars"] in manglik_houses
    mars_dignity, _ = _dignity("Mars", mars_sign)
    manglik_exceptions = []
    if manglik_flagged and mars_dignity in {"exalted", "own sign"}:
        manglik_exceptions.append("Mars dignity is a tradition-dependent mitigating factor; it is not treated as automatic cancellation.")
    if manglik_flagged:
        manglik_exceptions.append("Both partner charts and the chosen tradition's cancellation rules require review before a compatibility conclusion.")

    classical_signs = [str(planets[name]["sign"]) for name in CLASSICAL_PLANETS]
    rahu_sign = str(planets.get("Rahu", {}).get("sign", ""))
    if rahu_sign in SIGNS:
        rahu_index = SIGNS.index(rahu_sign)
        in_one_half = [((SIGNS.index(sign) - rahu_index) % 12) <= 6 for sign in classical_signs]
        kaal_sarp_flagged = all(in_one_half) or not any(in_one_half)
    else:
        kaal_sarp_flagged = False

    moon_sign = str(planets["Moon"]["sign"])
    neighbour_signs = {SIGNS[(SIGNS.index(moon_sign) - 1) % 12], SIGNS[(SIGNS.index(moon_sign) + 1) % 12]}
    neighbour_planets = [name for name in CLASSICAL_PLANETS if name != "Moon" and str(planets[name]["sign"]) in neighbour_signs]
    moon_kendra_planets = [
        name for name in CLASSICAL_PLANETS if name != "Moon" and _relative_house(moon_sign, str(planets[name]["sign"])) in {1, 4, 7, 10}
    ]
    kemadruma_flagged = not neighbour_planets

    yogas = [
        {
            "id": "gajakesari", "name": "Gajakesari Yoga", "status": "present" if gajakesari_present else "not present",
            "conditions": ["Moon and Jupiter are in the same or a kendra sign relationship", f"Observed relationship: house {moon_jupiter_distance + 1} from Moon"],
            "exceptions": ["No complete benefic/aspect or divisional-chart judgement is inferred by this screen."],
            "strength_score": gajakesari_strength, "strength_band": _strength_band(gajakesari_strength),
            "applicable_topics": ["general", "career", "relationships"],
        },
        {
            "id": "kendra-support", "name": "Kendra support", "status": "present" if kendra_planets else "not present",
            "conditions": [f"Planets in kendra houses from Lagna: {', '.join(kendra_planets) if kendra_planets else 'none'}"],
            "exceptions": ["Kendra placement alone is not a complete yoga or outcome prediction."],
            "strength_score": round(sum(_planet_strength(name, str(planets[name]["sign"]), houses[name])["score"] for name in kendra_planets) / len(kendra_planets), 1) if kendra_planets else 0,
            "strength_band": "review required", "applicable_topics": ["general"],
        },
    ]
    doshas = [
        {
            "id": "manglik", "name": "Manglik Dosha", "status": "flagged" if manglik_flagged else "not flagged",
            "conditions": [f"Mars is in house {houses['Mars']} from Lagna", "Configured screening houses: 1, 4, 7, 8, 12"],
            "exceptions": manglik_exceptions or ["No configured primary condition is present."],
            "strength_score": _planet_strength("Mars", mars_sign, houses["Mars"])["score"],
            "strength_band": _planet_strength("Mars", mars_sign, houses["Mars"])["band"],
            "applicable_topics": ["relationships"],
        },
        {
            "id": "kaal-sarp", "name": "Kaal Sarp pattern", "status": "review" if kaal_sarp_flagged else "not flagged",
            "conditions": ["All seven classical planets are screened against the Rahu-Ketu semicircle", f"Observed one-semicircle pattern: {'yes' if kaal_sarp_flagged else 'no'}"],
            "exceptions": ["Node conjunction and tradition-specific inclusion rules are not treated as cancellation automatically."],
            "strength_score": None, "strength_band": "review required", "applicable_topics": ["general"],
        },
        {
            "id": "kemadruma", "name": "Kemadruma pattern", "status": "review" if kemadruma_flagged else "not flagged",
            "conditions": [f"Planets in signs adjacent to Moon: {', '.join(neighbour_planets) if neighbour_planets else 'none'}"],
            "exceptions": [f"Moon-kendra review factors: {', '.join(moon_kendra_planets) if moon_kendra_planets else 'none'}", "Kendra and cancellation traditions require a full-chart review."],
            "strength_score": None, "strength_band": "review required", "applicable_topics": ["general"],
        },
    ]
    return {
        "rule_pack": "lahiri-parashari-screen-v1",
        "domain_strengths": _domain_strengths(ascendant_sign, planets),
        "yogas": yogas,
        "doshas": doshas,
        "method_notice": "Conditions use Lahiri sidereal signs and whole-sign houses. Strength scores are transparent screening heuristics; exceptions remain review items and do not guarantee or deny an event.",
    }


def focus_rule_summary(engine: dict[str, Any], domain: str | None) -> dict[str, Any] | None:
    """Return only the rule facts relevant to the visitor's stated life area."""
    if domain not in DOMAIN_RULES:
        return None
    relevant = [domain, "general"]
    return {
        "rule_pack": engine["rule_pack"],
        "domain_strength": engine["domain_strengths"][domain],
        "relevant_yogas": [item for item in engine["yogas"] if set(item["applicable_topics"]).intersection(relevant)],
        "relevant_doshas": [item for item in engine["doshas"] if domain in item["applicable_topics"]],
        "method_notice": engine["method_notice"],
    }
