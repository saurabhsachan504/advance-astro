import swisseph as swe

from .astrology import SIGNS, _positions, _utc_and_jd
from .config import Settings
from .rule_engine import evaluate_rule_engine
from .schemas import YogaDoshaRequest


def yoga_dosha_analyzer(request: YogaDoshaRequest, settings: Settings) -> dict:
    _, julian_day = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    ascendant = swe.houses_ex(
        julian_day, request.latitude, request.longitude, b"W", swe.FLG_SIDEREAL
    )[1][0] % 360
    planets = {planet.name: planet for planet in _positions(julian_day, sidereal=True)}

    engine = evaluate_rule_engine(
        ascendant_sign=SIGNS[int(ascendant // 30)],
        planet_rows=[{"name": item.name, "sign": item.sign, "longitude": item.longitude} for item in planets.values()],
    )

    def display_row(item: dict) -> dict:
        """Preserve the legacy display keys while exposing audited evidence."""
        return {
            "id": item["id"],
            "name": item["name"],
            "status": {"present": "Present", "flagged": "Flagged", "review": "Review", "not present": "Not present", "not flagged": "Not flagged"}.get(item["status"], str(item["status"])),
            "rule": " ".join(item["conditions"]),
            "conditions": item["conditions"],
            "exceptions": item["exceptions"],
            "strength_score": item["strength_score"],
            "strength_band": item["strength_band"],
            "applicable_topics": item["applicable_topics"],
        }

    # Present/review patterns are concise enough for a report. Keep the three
    # high-frequency screens visible even when absent so a visitor can see
    # that they were evaluated instead of assuming the app ignored them.
    primary_dosha_ids = {"manglik", "kaal-sarp", "kemadruma"}
    yogas = [display_row(item) for item in engine["yogas"] if item["status"] in {"present", "review"}]
    doshas = [
        display_row(item)
        for item in engine["doshas"]
        if item["status"] in {"flagged", "review"} or item["id"] in primary_dosha_ids
    ]

    return {
        "yogas": yogas,
        "doshas": doshas,
        "rule_engine": engine,
        "curated_yoga_dosha_bhanga_pack": engine["yoga_dosha_bhanga_pack"],
        "bhanga_review": engine["bhanga_review"],
        "chart_basis": {"ayanamsa": "Lahiri sidereal", "ascendant_longitude": round(ascendant, 4)},
        "notice": "Yoga and Dosha Analyzer includes additive Lahiri-Parashari screens plus a curated Yoga/Dosha/Bhanga review pack. It is not a complete chart judgement, compatibility conclusion, or guaranteed outcome.",
    }
