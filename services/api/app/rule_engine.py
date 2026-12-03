"""Versioned, evidence-first Lahiri-Parashari natal rule engine.

It separates calculated chart facts, configured traditional rules, and
exceptions that still require practitioner review. It is a screening layer,
not a deterministic prediction system.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any


SIGNS = (
    "Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra",
    "Scorpio", "Sagittarius", "Capricorn", "Aquarius", "Pisces",
)
NAKSHATRAS = (
    "Ashwini", "Bharani", "Krittika", "Rohini", "Mrigashira", "Ardra",
    "Punarvasu", "Pushya", "Ashlesha", "Magha", "Purva Phalguni",
    "Uttara Phalguni", "Hasta", "Chitra", "Swati", "Vishakha",
    "Anuradha", "Jyeshtha", "Mula", "Purva Ashadha", "Uttara Ashadha",
    "Shravana", "Dhanishta", "Shatabhisha", "Purva Bhadrapada",
    "Uttara Bhadrapada", "Revati",
)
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
KAAL_SARP_VARIANTS_BY_RAHU_HOUSE = {
    1: "Ananta", 2: "Kulika", 3: "Vasuki", 4: "Shankhapala",
    5: "Padma", 6: "Mahapadma", 7: "Takshaka", 8: "Karkotaka",
    9: "Shankhachuda", 10: "Ghataka", 11: "Vishadhara", 12: "Sheshanaga",
}


@lru_cache(maxsize=1)
def load_rule_pack() -> dict[str, Any]:
    """Load the reviewed, versioned rule metadata used by this engine."""
    path = Path(__file__).with_name("rule_packs") / "lahiri_parashari_v2.json"
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def load_yoga_dosha_bhanga_pack() -> dict[str, Any]:
    """Load the separately versioned yoga/dosha/bhanga review pack."""
    path = Path(__file__).with_name("rule_packs") / "yoga_dosha_bhanga_v3.json"
    return json.loads(path.read_text(encoding="utf-8"))


RULE_PACK = load_rule_pack()
YOGA_DOSHA_BHANGA_PACK = load_yoga_dosha_bhanga_pack()
CLASSICAL_PLANETS = tuple(RULE_PACK["classical_planets"])
ALL_RULE_PLANETS = tuple(RULE_PACK["planets"])
DOMAIN_RULES = {
    key: {**value, "houses": tuple(value["houses"]), "significators": tuple(value["significators"])}
    for key, value in RULE_PACK["event_domains"].items()
}


def _house_from_sign(ascendant_sign: str, sign: str) -> int:
    return ((SIGNS.index(sign) - SIGNS.index(ascendant_sign)) % 12) + 1


def _relative_house(first_sign: str, second_sign: str) -> int:
    return ((SIGNS.index(second_sign) - SIGNS.index(first_sign)) % 12) + 1


def _longitude(row: dict[str, Any]) -> float | None:
    value = row.get("longitude")
    return float(value) % 360 if isinstance(value, (int, float)) else None


def _dignity(planet: str, sign: str) -> tuple[str, int]:
    strength = RULE_PACK["strength"]
    if planet in EXALTATION_SIGNS and sign == EXALTATION_SIGNS[planet]:
        return "exalted", int(strength["exalted"])
    if planet in OWN_SIGNS and sign in OWN_SIGNS[planet]:
        return "own sign", int(strength["own_sign"])
    if planet in DEBILITATION_SIGNS and sign == DEBILITATION_SIGNS[planet]:
        return "debilitated", int(strength["debilitated"])
    return "neutral sign", 0


def _strength_band(score: float) -> str:
    if score >= 68:
        return "strong support"
    if score >= 54:
        return "moderate support"
    return "mixed support"


def _planet_strength(planet: str, sign: str, house: int) -> dict[str, Any]:
    strength = RULE_PACK["strength"]
    dignity, dignity_delta = _dignity(planet, sign)
    house_delta = (
        int(strength["kendra_house"]) if house in {1, 4, 7, 10}
        else int(strength["trine_house"]) if house in {1, 5, 9}
        else int(strength["dusthana_house"]) if house in {6, 8, 12}
        else 0
    )
    score = max(0, min(100, int(strength["base"]) + dignity_delta + house_delta))
    return {
        "planet": planet, "sign": sign, "house_from_lagna": house, "dignity": dignity,
        "score": score, "band": _strength_band(score),
        "factors": [f"{planet} is in {sign} ({dignity})", f"{planet} is in house {house} from Lagna"],
    }


def _screen_strength(planets: dict[str, dict[str, Any]], houses: dict[str, int], names: list[str] | tuple[str, ...], *, bonus: float = 0) -> float:
    """Score only the configured support behind a pattern, never its outcome."""
    scores = [
        _planet_strength(name, str(planets[name]["sign"]), houses[name])["score"]
        for name in names
        if name in planets and name in houses
    ]
    return round(max(0, min(100, (sum(scores) / len(scores) if scores else 0) + bonus)), 1)


def _nakshatra_pada(longitude: float) -> dict[str, Any]:
    span = 360 / 27
    index = min(26, int(longitude // span))
    return {
        "nakshatra": NAKSHATRAS[index],
        "pada": min(4, int((longitude % span) / (span / 4)) + 1),
        "method": "sidereal longitude divided into 27 equal nakshatras and four padas each",
    }


def _angular_distance(first: float, second: float) -> float:
    return min((first - second) % 360, (second - first) % 360)


def _matrix_catalogue() -> dict[str, Any]:
    return {name: {**definition, "configured": True} for name, definition in RULE_PACK["matrix_catalogue"].items()}


def _placement_evidence(ascendant_sign: str, planets: dict[str, dict[str, Any]], houses: dict[str, int]) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for planet in ALL_RULE_PLANETS:
        item = planets.get(planet)
        if not item:
            continue
        sign = str(item["sign"])
        evidence.extend([
            {"id": f"planet-in-sign:{planet.lower()}:{sign.lower()}", "family": "planet_in_sign", "status": "observed", "planet": planet, "sign": sign,
             "condition": f"{planet} is calculated in {sign}", "evidence": [f"sidereal sign: {sign}"], "exceptions": ["A planet-in-sign placement is not a standalone outcome rule."]},
            {"id": f"planet-in-house:{planet.lower()}:h{houses[planet]}", "family": "planet_in_house", "status": "observed", "planet": planet, "house": houses[planet],
             "condition": f"{planet} is calculated in house {houses[planet]} from {ascendant_sign} Lagna", "evidence": [f"whole-sign house: H{houses[planet]}"], "exceptions": ["Whole-sign house placement must be weighed with lordship, dignity and associations."]},
        ])
        longitude = _longitude(item)
        if longitude is not None:
            pada = _nakshatra_pada(longitude)
            evidence.append({
                "id": f"nakshatra-pada:{planet.lower()}:{pada['nakshatra'].lower().replace(' ', '-')}:p{pada['pada']}", "family": "nakshatra_pada", "status": "observed", "planet": planet,
                "nakshatra": pada["nakshatra"], "pada": pada["pada"], "condition": f"{planet} is calculated in {pada['nakshatra']} pada {pada['pada']}",
                "evidence": [pada["method"]], "exceptions": ["Nakshatra-pada detail adds context; it does not determine an event alone."],
            })
    return evidence


def _house_lord_evidence(ascendant_sign: str, planets: dict[str, dict[str, Any]], houses: dict[str, int]) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    for house in range(1, 13):
        sign = SIGNS[(SIGNS.index(ascendant_sign) + house - 1) % 12]
        lord = SIGN_LORDS[sign]
        item = planets.get(lord)
        if not item:
            continue
        evidence.append({
            "id": f"house-lord:{ascendant_sign.lower()}:h{house}:{lord.lower()}", "family": "house_lord", "status": "observed", "house": house, "house_sign": sign,
            "lord": lord, "lord_house": houses[lord], "lord_sign": str(item["sign"]), "condition": f"House {house} is {sign}; its lord {lord} is in house {houses[lord]}",
            "evidence": [f"whole-sign lordship: {sign} -> {lord}"], "exceptions": ["House-lord placement is assessed with aspects, dignity, periods and question context."],
        })
    return evidence


def _aspect_evidence(planets: dict[str, dict[str, Any]], houses: dict[str, int]) -> list[dict[str, Any]]:
    """Return configured Parashari graha-drishti observations."""
    evidence: list[dict[str, Any]] = []
    for planet in CLASSICAL_PLANETS:
        if planet not in planets:
            continue
        offsets = RULE_PACK["aspects"].get(planet, RULE_PACK["aspects"]["all_classical"])
        for offset in offsets:
            target_house = ((houses[planet] + int(offset) - 2) % 12) + 1
            receivers = [name for name, house in houses.items() if name != planet and house == target_house]
            evidence.append({
                "id": f"graha-drishti:{planet.lower()}:h{target_house}:from-{offset}", "family": "graha_drishti", "status": "observed", "aspecting_planet": planet,
                "from_house": houses[planet], "aspect_house_distance": int(offset), "target_house": target_house, "receiving_planets": receivers,
                "condition": f"{planet} has configured {offset}th-house graha drishti from H{houses[planet]} to H{target_house}", "evidence": [f"receiving planets: {', '.join(receivers) if receivers else 'none'}"],
                "exceptions": ["This pack uses configured Parashari graha drishti only; tradition variants are not merged into this rule."],
            })
    return evidence


def _conjunction_evidence(planets: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    evidence: list[dict[str, Any]] = []
    names = [name for name in ALL_RULE_PLANETS if name in planets]
    configured_orb = float(RULE_PACK["conjunction"]["orb_degrees"])
    for index, first in enumerate(names):
        for second in names[index + 1:]:
            first_longitude, second_longitude = _longitude(planets[first]), _longitude(planets[second])
            if first_longitude is not None and second_longitude is not None:
                distance = _angular_distance(first_longitude, second_longitude)
                if distance > configured_orb:
                    continue
                method, detail = "precise longitude", f"orb {round(distance, 2)}° (configured maximum {configured_orb:g}°)"
            elif str(planets[first]["sign"]) == str(planets[second]["sign"]):
                method, detail = "same-sign fallback", "exact orb unavailable because one or both longitudes were not supplied"
            else:
                continue
            evidence.append({
                "id": f"conjunction:{first.lower()}:{second.lower()}", "family": "conjunction", "status": "observed", "planets": [first, second], "method": method,
                "condition": f"{first} and {second} meet the configured conjunction screen", "evidence": [detail], "exceptions": ["Same-sign co-presence is not treated as an exact conjunction when longitude is unavailable."],
            })
    return evidence


def _dasha_evidence(active_dasha: dict[str, Any] | None) -> list[dict[str, Any]]:
    if not active_dasha:
        return []
    maha, antar = active_dasha.get("mahadasha_lord"), active_dasha.get("antardasha_lord")
    if not isinstance(maha, str) or not isinstance(antar, str):
        return []
    dates = [f"mahadasha: {maha}", f"antardasha: {antar}"]
    if active_dasha.get("antardasha_end"):
        dates.append(f"antardasha end: {active_dasha['antardasha_end']}")
    return [{"id": f"vimshottari:{maha.lower()}:{antar.lower()}", "family": "dasha", "status": "active", "mahadasha_lord": maha, "antardasha_lord": antar,
             "condition": f"Active Vimshottari period is {maha}/{antar}", "evidence": dates, "exceptions": ["A dasha is a timing layer and does not independently guarantee an event."]}]


def _domain_strengths(ascendant_sign: str, planets: dict[str, dict[str, Any]], houses: dict[str, int]) -> dict[str, dict[str, Any]]:
    summaries: dict[str, dict[str, Any]] = {}
    for key, rule in DOMAIN_RULES.items():
        lords: list[dict[str, Any]] = []
        for house in rule["houses"]:
            sign = SIGNS[(SIGNS.index(ascendant_sign) + house - 1) % 12]
            lord = SIGN_LORDS[sign]
            item = planets.get(lord)
            if item:
                detail = _planet_strength(lord, str(item["sign"]), houses[lord])
                detail.update({"relevant_house": house, "house_sign": sign, "role": f"lord of house {house}"})
                lords.append(detail)
        significators = [_planet_strength(name, str(planets[name]["sign"]), houses[name]) for name in rule["significators"] if name in planets]
        scores = [row["score"] for row in [*lords, *significators]]
        average = round(sum(scores) / len(scores), 1) if scores else 0.0
        summaries[key] = {"label": rule["label"], "relevant_houses": list(rule["houses"]), "house_lords": lords, "natural_significators": significators,
                          "strength_score": average, "strength_band": _strength_band(average), "notice": "This is a transparent rule-screen score, not a promise of an event or outcome."}
    return summaries


def _conjunction_fact(first: str, second: str, planets: dict[str, dict[str, Any]]) -> tuple[bool, str]:
    """Use precise longitude when available; retain a labelled fallback otherwise."""
    first_longitude, second_longitude = _longitude(planets.get(first, {})), _longitude(planets.get(second, {}))
    orb = float(YOGA_DOSHA_BHANGA_PACK["conjunction"]["orb_degrees"])
    if first_longitude is not None and second_longitude is not None:
        distance = _angular_distance(first_longitude, second_longitude)
        return distance <= orb, f"precise orb {round(distance, 2)}°; configured maximum {orb:g}°"
    same_sign = first in planets and second in planets and planets[first]["sign"] == planets[second]["sign"]
    return same_sign, "same-sign fallback; exact longitude orb unavailable"


def _house_lords(ascendant_sign: str) -> dict[int, str]:
    ascendant_index = SIGNS.index(ascendant_sign)
    return {
        house: SIGN_LORDS[SIGNS[(ascendant_index + house - 1) % 12]]
        for house in range(1, 13)
    }


def _configured_aspect_connection(first: str, second: str, houses: dict[str, int]) -> bool:
    """Check the declared Parashari aspect matrix in either direction."""
    for source, target in ((first, second), (second, first)):
        if source not in CLASSICAL_PLANETS or source not in houses or target not in houses:
            continue
        offsets = RULE_PACK["aspects"].get(source, RULE_PACK["aspects"]["all_classical"])
        for offset in offsets:
            target_house = ((houses[source] + int(offset) - 2) % 12) + 1
            if houses[target] == target_house:
                return True
    return False


def _lord_connection(
    first: str,
    second: str,
    planets: dict[str, dict[str, Any]],
    houses: dict[str, int],
    first_house: int,
    second_house: int,
    *,
    allow_aspect: bool = False,
) -> str | None:
    """Return the explicitly supported association between two distinct lords."""
    if first == second:
        return None
    conjunct, _ = _conjunction_fact(first, second, planets)
    if conjunct:
        return "conjunction"
    if houses[first] == second_house and houses[second] == first_house:
        return "sign exchange"
    if allow_aspect and _configured_aspect_connection(first, second, houses):
        return "configured graha drishti"
    return None


def _bhanga_review(
    planets: dict[str, dict[str, Any]],
    houses: dict[str, int],
    manglik_flagged: bool,
    manglik_hits: list[str],
    kemadruma_flagged: bool,
    moon_kendra_planets: list[str],
    kaal_sarp_flagged: bool,
    kaal_sarp_method: str,
) -> list[dict[str, Any]]:
    """Return only explicit mitigation/review facts, never automatic cancellation."""
    review: list[dict[str, Any]] = []
    mars_dignity, _ = _dignity("Mars", str(planets["Mars"]["sign"]))
    if manglik_flagged and mars_dignity in {"exalted", "own sign"}:
        review.append({"id": "manglik-dignity", "for": "manglik", "status": "mitigating-review", "condition": "Mars is exalted or in own sign.", "evidence": [f"Mars dignity: {mars_dignity}"], "effect": "mitigating factor only; no automatic cancellation"})
    if manglik_flagged and len(manglik_hits) > 1:
        review.append({"id": "manglik-reference-coverage", "for": "manglik", "status": "context-review", "condition": "Mars triggers more than one declared reference point.", "evidence": [f"Triggered references: {', '.join(manglik_hits)}"], "effect": "describes multi-reference pattern coverage only; it is not severity or a compatibility verdict"})
    if kaal_sarp_flagged:
        review.append({"id": "kaal-sarp-axis-review", "for": "kaal-sarp", "status": "context-review", "condition": "The full node axis, conjunction boundaries and birth-time reliability are reviewed.", "evidence": [f"Configured screen method: {kaal_sarp_method}"], "effect": "variant labels and outcome claims remain practitioner review only"})
    if kemadruma_flagged and moon_kendra_planets:
        review.append({"id": "kemadruma-kendra-from-moon", "for": "kemadruma", "status": "mitigating-review", "condition": "One or more classical planets occupy a Kendra from Moon.", "evidence": [f"Kendra-from-Moon planets: {', '.join(moon_kendra_planets)}"], "effect": "review factor; lineage-specific cancellation rules differ"})
    if kemadruma_flagged and houses["Moon"] in {1, 4, 7, 10}:
        review.append({"id": "kemadruma-moon-kendra", "for": "kemadruma", "status": "mitigating-review", "condition": "Moon occupies a Kendra from Lagna.", "evidence": [f"Moon is in H{houses['Moon']} from Lagna"], "effect": "review factor; not an automatic cancellation"})
    configured_benefics = YOGA_DOSHA_BHANGA_PACK["screening"]["benefics_for_configured_screens"]
    benefic_kendra = [planet for planet in configured_benefics if planet in houses and houses[planet] in {1, 4, 7, 10}]
    if kemadruma_flagged and benefic_kendra:
        review.append({"id": "kemadruma-benefic-kendra-lagna", "for": "kemadruma", "status": "mitigating-review", "condition": "A configured benefic occupies a Kendra from Lagna.", "evidence": [f"Kendra-from-Lagna benefic(s): {', '.join(benefic_kendra)}"], "effect": "review factor; not an automatic cancellation"})
    kendra = {1, 4, 7, 10}
    for planet in CLASSICAL_PLANETS:
        sign = str(planets[planet]["sign"])
        dignity, _ = _dignity(planet, sign)
        if dignity != "debilitated":
            continue
        dispositor = SIGN_LORDS[sign]
        exaltation_sign = EXALTATION_SIGNS[planet]
        exaltation_lord = SIGN_LORDS[exaltation_sign]
        support_planets = tuple(dict.fromkeys((dispositor, exaltation_lord)))
        lagna_supports = [name for name in support_planets if houses[name] in kendra]
        moon_supports = [
            name for name in support_planets
            if _relative_house(str(planets["Moon"]["sign"]), str(planets[name]["sign"])) in kendra
        ]
        if lagna_supports:
            review.append({"id": f"neecha-bhanga-kendra-lagna:{planet.lower()}", "for": "debilitation", "status": "mitigating-review", "planet": planet, "condition": "A debilitated planet's sign dispositor or exaltation-sign lord is in a Kendra from Lagna.", "evidence": [f"{planet} is debilitated in {sign}", f"Kendra-from-Lagna support planet(s): {', '.join(lagna_supports)}"], "effect": "configured Neecha-bhanga review indication; verify full traditional conditions"})
        if moon_supports:
            review.append({"id": f"neecha-bhanga-kendra-moon:{planet.lower()}", "for": "debilitation", "status": "mitigating-review", "planet": planet, "condition": "A debilitated planet's sign dispositor or exaltation-sign lord is in a Kendra from Moon.", "evidence": [f"{planet} is debilitated in {sign}", f"Kendra-from-Moon support planet(s): {', '.join(moon_supports)}"], "effect": "configured Neecha-bhanga review indication; verify full traditional conditions"})
    return review


def _yoga_dosha_screen(planets: dict[str, dict[str, Any]], houses: dict[str, int]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    screening = YOGA_DOSHA_BHANGA_PACK["screening"]
    kendra_houses, trikona_houses, dusthana_houses = {1, 4, 7, 10}, {1, 5, 9}, {6, 8, 12}
    classical_for_kaal_sarp = tuple(screening["kaal_sarp_classical_planets"])
    configured_benefics = tuple(screening["benefics_for_configured_screens"])
    moon_jupiter_distance = (houses["Jupiter"] - houses["Moon"]) % 12
    gajakesari_present = moon_jupiter_distance in {0, 3, 6, 9}
    gajakesari_strength = _screen_strength(planets, houses, ("Moon", "Jupiter"), bonus=4 if gajakesari_present else 0)
    kendra_planets = [name for name in CLASSICAL_PLANETS if houses[name] in kendra_houses]
    mars_sign = str(planets["Mars"]["sign"])
    manglik_reference_houses = {
        "Lagna": houses["Mars"],
        "Moon": _relative_house(str(planets["Moon"]["sign"]), mars_sign),
        "Venus": _relative_house(str(planets["Venus"]["sign"]), mars_sign),
    }
    manglik_screen_houses = set(screening["manglik_houses"])
    manglik_hits = [reference for reference in screening["manglik_reference_points"] if manglik_reference_houses[reference] in manglik_screen_houses]
    manglik_flagged = bool(manglik_hits)
    mars_dignity, _ = _dignity("Mars", mars_sign)
    manglik_exceptions = []
    if manglik_flagged and mars_dignity in {"exalted", "own sign"}:
        manglik_exceptions.append("Mars dignity is a tradition-dependent mitigating factor; it is not treated as automatic cancellation.")
    if manglik_flagged:
        manglik_exceptions.append("Both partner charts and the selected tradition's cancellation rules require review before a compatibility conclusion.")
    classical_signs, rahu_sign = [str(planets[name]["sign"]) for name in classical_for_kaal_sarp], str(planets.get("Rahu", {}).get("sign", ""))
    if rahu_sign in SIGNS:
        rahu_longitude = _longitude(planets.get("Rahu", {}))
        classical_longitudes = [_longitude(planets[name]) for name in classical_for_kaal_sarp]
        if rahu_longitude is not None and all(value is not None for value in classical_longitudes):
            node_arc = [((float(value) - rahu_longitude) % 360) for value in classical_longitudes]
            in_one_half = [value <= 180 for value in node_arc]
            kaal_sarp_method = "precise longitude node-axis screen"
        else:
            rahu_index = SIGNS.index(rahu_sign)
            in_one_half = [((SIGNS.index(sign) - rahu_index) % 12) <= 6 for sign in classical_signs]
            kaal_sarp_method = "same-sign node-axis fallback"
        kaal_sarp_flagged = all(in_one_half) or not any(in_one_half)
    else:
        kaal_sarp_flagged = False
        kaal_sarp_method = "not evaluated because Rahu placement is unavailable"
    kaal_sarp_variant = KAAL_SARP_VARIANTS_BY_RAHU_HOUSE.get(houses.get("Rahu")) if kaal_sarp_flagged else None
    moon_sign = str(planets["Moon"]["sign"])
    neighbours = {SIGNS[(SIGNS.index(moon_sign) - 1) % 12], SIGNS[(SIGNS.index(moon_sign) + 1) % 12]}
    kemadruma_excluded = set(screening["kemadruma_excluded_planets"])
    neighbour_planets = [name for name in CLASSICAL_PLANETS if name not in {"Moon", *kemadruma_excluded} and str(planets[name]["sign"]) in neighbours]
    moon_kendra_planets = [name for name in CLASSICAL_PLANETS if name != "Moon" and _relative_house(moon_sign, str(planets[name]["sign"])) in {1, 4, 7, 10}]
    kemadruma_flagged = not neighbour_planets
    moon_second_planets = [name for name in CLASSICAL_PLANETS if name not in {"Moon", *kemadruma_excluded} and _relative_house(moon_sign, str(planets[name]["sign"])) == 2]
    moon_twelfth_planets = [name for name in CLASSICAL_PLANETS if name not in {"Moon", *kemadruma_excluded} and _relative_house(moon_sign, str(planets[name]["sign"])) == 12]
    sunapha_present = bool(moon_second_planets)
    anapha_present = bool(moon_twelfth_planets)
    durudhara_present = sunapha_present and anapha_present
    adhi_positions = {planet: _relative_house(moon_sign, str(planets[planet]["sign"])) for planet in configured_benefics}
    adhi_present = all(position in {6, 7, 8} for position in adhi_positions.values())
    parivartana_links = [
        f"{first} ({planets[first]['sign']}) ↔ {second} ({planets[second]['sign']})"
        for index, first in enumerate(CLASSICAL_PLANETS)
        for second in CLASSICAL_PLANETS[index + 1:]
        if SIGN_LORDS[str(planets[first]["sign"])] == second and SIGN_LORDS[str(planets[second]["sign"])] == first
    ]
    sun_mercury, sun_mercury_evidence = _conjunction_fact("Sun", "Mercury", planets)
    moon_mars, moon_mars_evidence = _conjunction_fact("Moon", "Mars", planets)
    ascendant_index = (SIGNS.index(str(planets["Sun"]["sign"])) - houses["Sun"] + 1) % 12
    ascendant_sign = SIGNS[ascendant_index]
    house_lords = _house_lords(ascendant_sign)
    raja_links: list[str] = []
    for kendra_house in kendra_houses:
        for trikona_house in trikona_houses:
            first, second = house_lords[kendra_house], house_lords[trikona_house]
            if first == second:
                continue
            connection = _lord_connection(first, second, planets, houses, kendra_house, trikona_house, allow_aspect=True)
            if connection:
                raja_links.append(f"H{kendra_house} lord {first} and H{trikona_house} lord {second} ({connection})")
    vipareeta_specs = (
        ("vipareeta-harsha", "Harsha Vipareeta pattern", 6, ["general", "career"]),
        ("vipareeta-sarala", "Sarala Vipareeta pattern", 8, ["general"]),
        ("vipareeta-vimala", "Vimala Vipareeta pattern", 12, ["general", "foreign"]),
    )
    vipareeta_yogas = []
    for identifier, name, source_house, topics in vipareeta_specs:
        lord = house_lords[source_house]
        flagged = houses[lord] in dusthana_houses
        vipareeta_yogas.append({
            "id": identifier, "name": name, "status": "review" if flagged else "not present",
            "conditions": [f"H{source_house} lord {lord} is in H{houses[lord]} from Lagna", "Configured dusthana houses: 6, 8, 12"],
            "exceptions": ["Vipareeta interpretations vary by lineage; dignity, association and full-chart context require review."],
            "strength_score": None, "strength_band": "review required", "applicable_topics": topics,
        })
    mahapurusha_specs = (
        ("ruchaka", "Ruchaka Mahapurusha Yoga", "Mars", ["general", "career"]),
        ("bhadra", "Bhadra Mahapurusha Yoga", "Mercury", ["general", "career", "education"]),
        ("hamsa", "Hamsa Mahapurusha Yoga", "Jupiter", ["general", "career", "relationships", "children"]),
        ("malavya", "Malavya Mahapurusha Yoga", "Venus", ["general", "relationships", "money"]),
        ("sasa", "Sasa Mahapurusha Yoga", "Saturn", ["general", "career"]),
    )
    mahapurusha_yogas = []
    for identifier, name, planet, topics in mahapurusha_specs:
        strength = _planet_strength(planet, str(planets[planet]["sign"]), houses[planet])
        present = strength["dignity"] in {"exalted", "own sign"} and houses[planet] in kendra_houses
        mahapurusha_yogas.append({
            "id": identifier, "name": name, "status": "present" if present else "not present",
            "conditions": [f"{planet} dignity: {strength['dignity']}", f"{planet} is in H{houses[planet]} from Lagna", "Configured Kendras: H1, H4, H7, H10"],
            "exceptions": ["This is a natal placement screen; aspects, combustion, lordship, divisional support and dasha remain separate review factors."],
            "strength_score": strength["score"], "strength_band": strength["band"], "applicable_topics": topics,
        })
    dharma_karma_connection = _lord_connection(house_lords[9], house_lords[10], planets, houses, 9, 10, allow_aspect=True)
    dhana_links: list[str] = []
    seen_dhana_pairs: set[tuple[str, str]] = set()
    for wealth_house in (2, 11):
        for fortune_house in (5, 9):
            first, second = house_lords[wealth_house], house_lords[fortune_house]
            pair = tuple(sorted((first, second)))
            if pair in seen_dhana_pairs:
                continue
            seen_dhana_pairs.add(pair)
            connection = _lord_connection(first, second, planets, houses, wealth_house, fortune_house, allow_aspect=True)
            if connection:
                dhana_links.append(f"H{wealth_house} lord {first} and H{fortune_house} lord {second} ({connection})")
    dhana_placements = [
        f"H{wealth_house} lord {house_lords[wealth_house]} in H{houses[house_lords[wealth_house]]}"
        for wealth_house in (2, 11)
        if houses[house_lords[wealth_house]] in {2, 5, 9, 11}
    ]
    grahan_sun = [node for node in ("Rahu", "Ketu") if node in planets and _conjunction_fact("Sun", node, planets)[0]]
    grahan_moon = [node for node in ("Rahu", "Ketu") if node in planets and _conjunction_fact("Moon", node, planets)[0]]
    guru_chandal = [node for node in ("Rahu", "Ketu") if node in planets and _conjunction_fact("Jupiter", node, planets)[0]]
    shrapit = "Rahu" in planets and _conjunction_fact("Saturn", "Rahu", planets)[0]
    malefics = ("Mars", "Saturn", "Rahu", "Ketu")
    relationship_papakartari = {
        6: [planet for planet in malefics if houses.get(planet) == 6],
        8: [planet for planet in malefics if houses.get(planet) == 8],
    }
    career_papakartari = {
        9: [planet for planet in malefics if houses.get(planet) == 9],
        11: [planet for planet in malefics if houses.get(planet) == 11],
    }
    relationship_papakartari_flagged = all(relationship_papakartari.values())
    career_papakartari_flagged = all(career_papakartari.values())
    moon_jupiter_relative_house = moon_jupiter_distance + 1
    shakata_flagged = moon_jupiter_relative_house in {6, 8, 12}
    moon_papakartari = {
        2: [planet for planet in malefics if planet in houses and _relative_house(moon_sign, str(planets[planet]["sign"])) == 2],
        12: [planet for planet in malefics if planet in houses and _relative_house(moon_sign, str(planets[planet]["sign"])) == 12],
    }
    moon_papakartari_flagged = all(moon_papakartari.values())
    raja_support_planets = list({house_lords[house] for house in kendra_houses | trikona_houses})
    dhana_support_planets = list({house_lords[house] for house in (2, 5, 9, 11)})
    yogas = [
        {"id": "gajakesari", "name": "Gajakesari Yoga", "status": "present" if gajakesari_present else "not present", "conditions": ["Moon and Jupiter are in the same or a kendra sign relationship", f"Observed relationship: house {moon_jupiter_distance + 1} from Moon"], "exceptions": ["No complete benefic/aspect or divisional-chart judgement is inferred by this screen."], "strength_score": gajakesari_strength, "strength_band": _strength_band(gajakesari_strength), "applicable_topics": ["general", "career", "relationships"]},
        {"id": "kendra-support", "name": "Kendra support", "status": "present" if kendra_planets else "not present", "conditions": [f"Planets in kendra houses from Lagna: {', '.join(kendra_planets) if kendra_planets else 'none'}"], "exceptions": ["Kendra placement alone is not a complete yoga or outcome prediction."], "strength_score": _screen_strength(planets, houses, kendra_planets), "strength_band": "review required", "applicable_topics": ["general"]},
        {"id": "budha-aditya", "name": "Budha-Aditya Yoga", "status": "present" if sun_mercury else "not present", "conditions": ["Sun and Mercury meet the configured conjunction screen", sun_mercury_evidence], "exceptions": ["Combustion, dignity, house lordship and the complete chart remain separate review factors."], "strength_score": _screen_strength(planets, houses, ("Sun", "Mercury"), bonus=4 if sun_mercury else 0), "strength_band": "review required", "applicable_topics": ["general", "career", "education"]},
        {"id": "chandra-mangala", "name": "Chandra-Mangala Yoga", "status": "present" if moon_mars else "not present", "conditions": ["Moon and Mars meet the configured conjunction screen", moon_mars_evidence], "exceptions": ["This screen does not infer financial outcomes from the pattern alone."], "strength_score": _screen_strength(planets, houses, ("Moon", "Mars"), bonus=4 if moon_mars else 0), "strength_band": "review required", "applicable_topics": ["general", "money", "career"]},
        {"id": "sunapha", "name": "Sunapha pattern", "status": "present" if sunapha_present else "not present", "conditions": [f"Configured planets in H2 from Moon: {', '.join(moon_second_planets) or 'none'}", "Sun is excluded by this pack's declared screen"], "exceptions": ["Definitions and benefits vary by lineage; this pattern does not promise wealth or status."], "strength_score": _screen_strength(planets, houses, moon_second_planets), "strength_band": "review required", "applicable_topics": ["general", "money"]},
        {"id": "anapha", "name": "Anapha pattern", "status": "present" if anapha_present else "not present", "conditions": [f"Configured planets in H12 from Moon: {', '.join(moon_twelfth_planets) or 'none'}", "Sun is excluded by this pack's declared screen"], "exceptions": ["Definitions and benefits vary by lineage; this pattern does not promise wealth or status."], "strength_score": _screen_strength(planets, houses, moon_twelfth_planets), "strength_band": "review required", "applicable_topics": ["general", "money"]},
        {"id": "durudhara", "name": "Durudhara pattern", "status": "present" if durudhara_present else "not present", "conditions": [f"H2 from Moon: {', '.join(moon_second_planets) or 'none'}", f"H12 from Moon: {', '.join(moon_twelfth_planets) or 'none'}"], "exceptions": ["This is a Moon-relative screen only; it does not replace whole-chart assessment."], "strength_score": _screen_strength(planets, houses, [*moon_second_planets, *moon_twelfth_planets]), "strength_band": "review required", "applicable_topics": ["general", "money"]},
        {"id": "adhi", "name": "Adhi Yoga screen", "status": "review" if adhi_present else "not present", "conditions": [f"Mercury/Jupiter/Venus from Moon: H{adhi_positions['Mercury']}/H{adhi_positions['Jupiter']}/H{adhi_positions['Venus']}", "Configured qualifying houses: H6, H7, H8 from Moon"], "exceptions": ["This screen states a bounded formation only; strength, associations and definition variants require review."], "strength_score": _screen_strength(planets, houses, configured_benefics, bonus=4 if adhi_present else 0), "strength_band": "review required", "applicable_topics": ["general", "career"]},
        {"id": "parivartana", "name": "Parivartana (sign-exchange) link", "status": "review" if parivartana_links else "not present", "conditions": ["Two configured classical planets occupy each other's signs", *(parivartana_links or ["Observed exchanges: none"])], "exceptions": ["The houses ruled, dignity and associations determine context; an exchange alone does not promise an outcome."], "strength_score": _screen_strength(planets, houses, CLASSICAL_PLANETS, bonus=3 * len(parivartana_links)), "strength_band": "review required", "applicable_topics": ["general", "career", "money", "relationships"]},
        *mahapurusha_yogas,
        {"id": "dharma-karmadhipati", "name": "Dharma-Karmadhipati link", "status": "review" if dharma_karma_connection else "not present", "conditions": [f"H9 lord: {house_lords[9]}", f"H10 lord: {house_lords[10]}", f"Observed connection: {dharma_karma_connection or 'none'}"], "exceptions": ["This bounded screen requires distinct lords and does not infer status, profession or result from one link alone."], "strength_score": _screen_strength(planets, houses, (house_lords[9], house_lords[10]), bonus=5 if dharma_karma_connection else 0), "strength_band": "review required", "applicable_topics": ["general", "career"]},
        {"id": "dhana-lord-link", "name": "Dhana lord link", "status": "review" if dhana_links or dhana_placements else "not present", "conditions": ["Configured links connect H2/H11 lords with H5/H9 lords by conjunction, sign exchange or configured graha drishti", *(dhana_links or ["Observed lord connections: none"]), *(dhana_placements or ["Observed configured wealth/fortune placements: none"])], "exceptions": ["This is not a wealth promise; income, assets and financial decisions require the full chart and real-world planning."], "strength_score": _screen_strength(planets, houses, dhana_support_planets, bonus=4 * len(dhana_links) + 2 * len(dhana_placements)), "strength_band": "review required", "applicable_topics": ["money", "career"]},
        {"id": "raja-yoga-link", "name": "Kendra-Trikona lord link", "status": "review" if raja_links else "not present", "conditions": ["A distinct Kendra and Trikona lord are connected by configured conjunction, sign exchange or graha drishti", *(raja_links or ["Observed connections: none"])], "exceptions": ["This is a bounded relationship screen, not a final Raja Yoga judgement."], "strength_score": _screen_strength(planets, houses, raja_support_planets, bonus=4 * len(raja_links)), "strength_band": "review required", "applicable_topics": ["general", "career", "relationships"]},
        *vipareeta_yogas,
    ]
    doshas = [
        {"id": "manglik", "name": "Manglik screening", "status": "flagged" if manglik_flagged else "not flagged", "conditions": [f"Mars from Lagna/Moon/Venus: H{manglik_reference_houses['Lagna']}/H{manglik_reference_houses['Moon']}/H{manglik_reference_houses['Venus']}", f"Configured screening houses: {', '.join(str(house) for house in sorted(manglik_screen_houses))}; triggered references: {', '.join(manglik_hits) if manglik_hits else 'none'}"], "exceptions": manglik_exceptions or ["No configured primary condition is present."], "strength_score": _screen_strength(planets, houses, ("Mars",), bonus=4 * len(manglik_hits)), "strength_band": _strength_band(_screen_strength(planets, houses, ("Mars",), bonus=4 * len(manglik_hits))), "pattern_coverage": {"triggered_reference_count": len(manglik_hits), "declared_reference_count": len(screening["manglik_reference_points"]), "triggered_references": manglik_hits}, "applicable_topics": ["relationships"]},
        {"id": "kaal-sarp", "name": "Kaal Sarp pattern", "status": "review" if kaal_sarp_flagged else "not flagged", "conditions": ["All seven classical planets are screened against the Rahu-Ketu semicircle", f"Observed one-semicircle pattern: {'yes' if kaal_sarp_flagged else 'no'}", f"Screen method: {kaal_sarp_method}", f"Rahu house from Lagna: H{houses['Rahu']}" if "Rahu" in houses else "Rahu house: unavailable", f"Configured Rahu-house variant label: {kaal_sarp_variant}" if kaal_sarp_variant else "Configured variant label: not applicable"], "exceptions": ["Variant labels are descriptive only; node conjunction and tradition-specific inclusion rules are not treated as cancellation automatically."], "strength_score": 100.0 if kaal_sarp_flagged else 0.0, "strength_band": "review required", "pattern_coverage": {"method": kaal_sarp_method, "classical_planet_count": len(classical_for_kaal_sarp), "variant": kaal_sarp_variant}, "applicable_topics": ["general"]},
        {"id": "kemadruma", "name": "Kemadruma pattern", "status": "review" if kemadruma_flagged else "not flagged", "conditions": [f"Configured planets in signs adjacent to Moon: {', '.join(neighbour_planets) if neighbour_planets else 'none'}", f"Moon-kendra review factors: {', '.join(moon_kendra_planets) if moon_kendra_planets else 'none'}"], "exceptions": ["Sun is excluded by this pack's declared neighbouring-sign screen.", "Kendra and cancellation traditions require a full-chart review."], "strength_score": 100.0 if kemadruma_flagged else 0.0, "strength_band": "review required", "pattern_coverage": {"adjacent_planets": neighbour_planets, "moon_kendra_planets": moon_kendra_planets}, "applicable_topics": ["general"]},
        {"id": "moon-papakartari", "name": "Moon Papakartari screen", "status": "review" if moon_papakartari_flagged else "not flagged", "conditions": ["Configured malefics are Mars, Saturn, Rahu and Ketu", f"H2 from Moon malefics: {', '.join(moon_papakartari[2]) or 'none'}", f"H12 from Moon malefics: {', '.join(moon_papakartari[12]) or 'none'}"], "exceptions": ["This is a narrow Moon-relative enclosure screen, not a mental-health, character or life-outcome judgement."], "strength_score": None, "strength_band": "review required", "applicable_topics": ["general"]},
        {"id": "grahan-sun", "name": "Solar Grahan pattern", "status": "review" if grahan_sun else "not flagged", "conditions": ["Sun meets Rahu or Ketu under the configured conjunction screen", f"Node(s) meeting screen: {', '.join(grahan_sun) if grahan_sun else 'none'}"], "exceptions": ["This is a conjunction pattern, not a character or life-outcome verdict."], "strength_score": None, "strength_band": "review required", "applicable_topics": ["general"]},
        {"id": "grahan-moon", "name": "Lunar Grahan pattern", "status": "review" if grahan_moon else "not flagged", "conditions": ["Moon meets Rahu or Ketu under the configured conjunction screen", f"Node(s) meeting screen: {', '.join(grahan_moon) if grahan_moon else 'none'}"], "exceptions": ["This is a conjunction pattern, not a character or mental-health verdict."], "strength_score": None, "strength_band": "review required", "applicable_topics": ["general"]},
        {"id": "guru-chandal", "name": "Jupiter-node conjunction pattern", "status": "review" if guru_chandal else "not flagged", "conditions": ["Jupiter meets Rahu or Ketu under the configured conjunction screen", f"Node(s) meeting screen: {', '.join(guru_chandal) if guru_chandal else 'none'}"], "exceptions": ["This traditional pattern label is not a moral, character or life-outcome judgement."], "strength_score": None, "strength_band": "review required", "applicable_topics": ["general"]},
        {"id": "shrapit", "name": "Saturn-Rahu conjunction pattern", "status": "review" if shrapit else "not flagged", "conditions": ["Saturn meets Rahu under the configured conjunction screen", f"Observed conjunction: {'yes' if shrapit else 'no'}"], "exceptions": ["This traditional pattern label is not a curse, punishment or deterministic outcome claim."], "strength_score": None, "strength_band": "review required", "applicable_topics": ["general"]},
        {"id": "relationship-papakartari", "name": "Relationship-house Papakartari screen", "status": "review" if relationship_papakartari_flagged else "not flagged", "conditions": ["Configured malefics are Mars, Saturn, Rahu and Ketu", f"H6 malefics: {', '.join(relationship_papakartari[6]) or 'none'}", f"H8 malefics: {', '.join(relationship_papakartari[8]) or 'none'}"], "exceptions": ["This is a narrow whole-sign enclosure screen, not a relationship prediction or compatibility verdict."], "strength_score": None, "strength_band": "review required", "applicable_topics": ["relationships"]},
        {"id": "career-papakartari", "name": "Career-house Papakartari screen", "status": "review" if career_papakartari_flagged else "not flagged", "conditions": ["Configured malefics are Mars, Saturn, Rahu and Ketu", f"H9 malefics: {', '.join(career_papakartari[9]) or 'none'}", f"H11 malefics: {', '.join(career_papakartari[11]) or 'none'}"], "exceptions": ["This is a narrow whole-sign enclosure screen, not a career prediction or a statement about personal ability."], "strength_score": None, "strength_band": "review required", "applicable_topics": ["career"]},
        {"id": "shakata", "name": "Shakata pattern", "status": "review" if shakata_flagged else "not flagged", "conditions": ["Jupiter is sixth, eighth or twelfth from Moon", f"Observed Jupiter placement: H{moon_jupiter_relative_house} from Moon"], "exceptions": ["Traditional Shakata definitions and mitigating factors differ; the pattern requires full-chart review."], "strength_score": None, "strength_band": "review required", "applicable_topics": ["general", "money"]},
    ]
    return yogas, doshas, _bhanga_review(
        planets,
        houses,
        manglik_flagged,
        manglik_hits,
        kemadruma_flagged,
        moon_kendra_planets,
        kaal_sarp_flagged,
        kaal_sarp_method,
    )


def evaluate_rule_engine(ascendant_sign: str, planet_rows: list[dict[str, Any]], active_dasha: dict[str, Any] | None = None) -> dict[str, Any]:
    """Evaluate documented chart conditions, preserving evidence for every observation.

    Longitude is optional for backwards compatibility. Supplying it enables exact
    conjunction and nakshatra-pada observations. ``active_dasha`` may contain
    the current calculated Vimshottari period.
    """
    planets = {str(row["name"]): row for row in planet_rows if row.get("name") and row.get("sign") in SIGNS}
    if ascendant_sign not in SIGNS or not all(name in planets for name in CLASSICAL_PLANETS):
        raise ValueError("Rule engine requires a Lahiri ascendant and all seven classical planets")
    houses = {name: _house_from_sign(ascendant_sign, str(item["sign"])) for name, item in planets.items()}
    yogas, doshas, bhanga_review = _yoga_dosha_screen(planets, houses)
    evidence = [*_placement_evidence(ascendant_sign, planets, houses), *_house_lord_evidence(ascendant_sign, planets, houses), *_aspect_evidence(planets, houses), *_conjunction_evidence(planets), *_dasha_evidence(active_dasha)]
    family_counts: dict[str, int] = {}
    for item in evidence:
        family_counts[item["family"]] = family_counts.get(item["family"], 0) + 1
    return {"rule_pack": RULE_PACK["id"], "rule_pack_version": RULE_PACK["version"], "rule_catalogue": _matrix_catalogue(), "observed_rule_counts": family_counts,
            "yoga_dosha_bhanga_pack": {"id": YOGA_DOSHA_BHANGA_PACK["id"], "version": YOGA_DOSHA_BHANGA_PACK["version"]},
            "domain_strengths": _domain_strengths(ascendant_sign, planets, houses), "evidence": evidence, "yogas": yogas, "doshas": doshas,
            "bhanga_review": bhanga_review,
            "method_notice": "Conditions use Lahiri sidereal signs and whole-sign houses. Strength scores are transparent screening heuristics; exceptions remain review items and do not guarantee or deny an event.", "guardrails": [*RULE_PACK["guardrails"], *YOGA_DOSHA_BHANGA_PACK["guardrails"]]}


def focus_rule_summary(engine: dict[str, Any], domain: str | None) -> dict[str, Any] | None:
    """Return compact, question-relevant rule evidence for the chat layer."""
    if domain not in DOMAIN_RULES:
        return None
    relevant_houses = set(DOMAIN_RULES[domain]["houses"])
    relevant_planets = {item["planet"] for item in engine["domain_strengths"][domain]["natural_significators"]}
    relevant_planets.update(item["planet"] for item in engine["domain_strengths"][domain]["house_lords"])
    evidence = [item for item in engine["evidence"] if item["family"] == "dasha" or item.get("house") in relevant_houses or item.get("lord_house") in relevant_houses or item.get("target_house") in relevant_houses or item.get("planet") in relevant_planets or item.get("aspecting_planet") in relevant_planets]
    bhanga_for_domain = {"relationships": {"manglik"}}.get(domain, set())
    return {"rule_pack": engine["rule_pack"], "rule_pack_version": engine["rule_pack_version"], "domain_strength": engine["domain_strengths"][domain], "relevant_evidence": evidence[:24],
            "relevant_yogas": [item for item in engine["yogas"] if domain in item["applicable_topics"]], "relevant_doshas": [item for item in engine["doshas"] if domain in item["applicable_topics"]],
            "relevant_bhanga_review": [item for item in engine["bhanga_review"] if item["for"] in bhanga_for_domain], "method_notice": engine["method_notice"]}
