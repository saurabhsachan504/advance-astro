"""Deterministic Vedic and Western calculation helpers used by advanced routes.

Interpretive choices are deliberately returned as transparent rules rather than
presented as certainty. Times are local civil times unless noted otherwise.
"""

import json
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

import swisseph as swe

from .astrology import (
    NAKSHATRAS,
    PLANETS,
    SIGNS,
    VIMSHOTTARI_LORDS,
    VIMSHOTTARI_YEARS,
    _aspects,
    _format_planet,
    _kp_sublord,
    _positions,
    _utc_and_jd,
)
from .config import Settings
from .explanatory_packs import ashtakavarga_pack, divisional_pack, jaimini_pack, kp_pack, muhurat_pack
from .matchmaking_rules import evaluate_classical_ashtakoota
from .rule_engine import evaluate_rule_engine
from .schemas import CalendarMonthRequest, CalendarRequest, ChartRequest, DashaRequest, GocharDashboardRequest, JaiminiRequest, KPRequest, KundliRequest, MatchmakingRequest, MuhuratRequest, PrashnaRequest, TransitRequest, VarshaphalRequest

NAKSHATRA_SPAN = 360 / 27
DASHA_YEAR_DAYS = 365.2425
RAHU_SEGMENTS = [8, 2, 7, 5, 6, 4, 3]  # Sunday to Saturday; one-indexed daylight segment
CHOGHADIYA = {
    6: ["Udveg", "Char", "Labh", "Amrit", "Kaal", "Shubh", "Rog", "Udveg"],
    0: ["Amrit", "Kaal", "Shubh", "Rog", "Udveg", "Char", "Labh", "Amrit"],
    1: ["Rog", "Udveg", "Char", "Labh", "Amrit", "Kaal", "Shubh", "Rog"],
    2: ["Labh", "Amrit", "Kaal", "Shubh", "Rog", "Udveg", "Char", "Labh"],
    3: ["Shubh", "Rog", "Udveg", "Char", "Labh", "Amrit", "Kaal", "Shubh"],
    4: ["Char", "Labh", "Amrit", "Kaal", "Shubh", "Rog", "Udveg", "Char"],
    5: ["Kaal", "Shubh", "Rog", "Udveg", "Char", "Labh", "Amrit", "Kaal"],
}
FAVOURABLE = {"Amrit", "Shubh", "Labh"}
EVENT_FAVOURABLE = {
    "marriage": {"Amrit", "Shubh", "Labh"},
    "business_launch": {"Amrit", "Shubh", "Labh", "Char"},
    "office_inauguration": {"Amrit", "Shubh", "Labh"},
    "travel": {"Char", "Labh", "Amrit"},
    "naming_ceremony": {"Amrit", "Shubh", "Labh"},
    "property_purchase": {"Amrit", "Shubh", "Labh"},
    "griha_pravesh": {"Amrit", "Shubh", "Labh"},
    "vehicle_purchase": {"Amrit", "Shubh", "Labh", "Char"},
}

# A transparent, conservative event screen layered on top of Choghadiya.  The
# values are deliberately declared in code instead of being hidden behind a
# generic "auspicious" score.  They are a shared baseline only: regional
# Panchang, family practice, tara-bala, lagna shuddhi and a priest's selected
# tradition can legitimately use additional or different rules.
#
# Tithis are stored by name-number (1..15) and therefore apply in either
# Paksha. Weekdays use Python's Monday=0 through Sunday=6 convention.
MUHURAT_EVENT_RULES = {
    "marriage": {
        "nakshatras": {"Rohini", "Mrigashira", "Uttara Phalguni", "Hasta", "Chitra", "Anuradha", "Uttara Ashadha", "Uttara Bhadrapada", "Revati"},
        "tithis": {2, 3, 5, 6, 7, 10, 11, 12, 13},
        "weekdays": {0, 2, 3, 4},
        "preferred_nakshatras": {"Rohini", "Uttara Phalguni", "Uttara Bhadrapada", "Revati"},
        "preferred_weekdays": {3, 4},
    },
    "griha_pravesh": {
        "nakshatras": {"Rohini", "Mrigashira", "Uttara Phalguni", "Hasta", "Chitra", "Anuradha", "Uttara Ashadha", "Uttara Bhadrapada", "Revati"},
        "tithis": {2, 3, 5, 6, 7, 10, 11, 12, 13},
        "weekdays": {0, 2, 3, 4},
        "preferred_nakshatras": {"Rohini", "Uttara Phalguni", "Uttara Ashadha", "Uttara Bhadrapada", "Revati"},
        "preferred_weekdays": {0, 3, 4},
    },
    "property_purchase": {
        "nakshatras": {"Rohini", "Mrigashira", "Uttara Phalguni", "Hasta", "Anuradha", "Uttara Ashadha", "Uttara Bhadrapada", "Revati"},
        "tithis": {2, 3, 5, 6, 7, 10, 11, 12, 13},
        "weekdays": {0, 2, 3, 4},
        "preferred_nakshatras": {"Rohini", "Uttara Phalguni", "Uttara Ashadha", "Uttara Bhadrapada"},
        "preferred_weekdays": {3, 4},
    },
    "vehicle_purchase": {
        "nakshatras": {"Ashwini", "Rohini", "Mrigashira", "Punarvasu", "Pushya", "Hasta", "Chitra", "Swati", "Anuradha", "Shravana", "Dhanishta", "Shatabhisha", "Revati"},
        "tithis": {1, 2, 3, 5, 6, 7, 8, 10, 11, 12, 13, 15},
        "weekdays": {0, 2, 3, 4, 5, 6},
        "preferred_nakshatras": {"Punarvasu", "Pushya", "Swati", "Shravana", "Dhanishta", "Shatabhisha"},
        "preferred_weekdays": {0, 2, 4, 5},
    },
    "business_launch": {
        "nakshatras": {"Ashwini", "Rohini", "Mrigashira", "Punarvasu", "Pushya", "Uttara Phalguni", "Hasta", "Chitra", "Anuradha", "Uttara Ashadha", "Uttara Bhadrapada", "Revati"},
        "tithis": {1, 2, 3, 5, 6, 7, 8, 10, 11, 13, 15},
        "weekdays": {0, 2, 3, 4, 5},
        "preferred_nakshatras": {"Pushya", "Uttara Phalguni", "Anuradha", "Revati"},
        "preferred_weekdays": {2, 3, 4},
    },
    # Opening a place of work is related to, but not identical with, launching
    # commercial activity. Keep its Panchang screen separate so the ranking
    # can choose a different verified local window when the range supports it.
    "office_inauguration": {
        "nakshatras": {"Rohini", "Mrigashira", "Punarvasu", "Pushya", "Hasta", "Anuradha", "Shravana", "Dhanishta", "Revati"},
        "tithis": {2, 3, 5, 6, 7, 10, 11, 12, 13},
        "weekdays": {0, 2, 3, 4},
        "preferred_nakshatras": {"Pushya", "Hasta", "Anuradha", "Shravana"},
        "preferred_weekdays": {2, 3, 4},
    },
    "travel": {
        "nakshatras": {"Ashwini", "Mrigashira", "Punarvasu", "Pushya", "Hasta", "Anuradha", "Shravana", "Dhanishta", "Revati"},
        "tithis": {2, 3, 5, 7, 10, 11, 13},
        "weekdays": {0, 2, 3, 4, 5, 6},
        "preferred_nakshatras": {"Ashwini", "Punarvasu", "Pushya", "Shravana", "Revati"},
        "preferred_weekdays": {0, 2, 3, 4},
    },
    "naming_ceremony": {
        "nakshatras": {"Ashwini", "Rohini", "Mrigashira", "Punarvasu", "Pushya", "Uttara Phalguni", "Hasta", "Swati", "Anuradha", "Shravana", "Dhanishta", "Shatabhisha", "Revati"},
        "tithis": {2, 3, 5, 6, 7, 10, 11, 12, 13},
        "weekdays": {0, 2, 3, 4},
        "preferred_nakshatras": {"Pushya", "Rohini", "Hasta", "Shravana", "Revati"},
        "preferred_weekdays": {0, 3, 4},
    },
}
MUHURAT_EVENT_LABELS = {
    "marriage": "Marriage",
    "business_launch": "Business launch",
    "office_inauguration": "Office inauguration",
    "travel": "Travel",
    "naming_ceremony": "Naming ceremony",
    "property_purchase": "Property purchase",
    "griha_pravesh": "Griha Pravesh / housewarming",
    "vehicle_purchase": "Vehicle purchase",
}

CHARA_KARAKAS = ["Atmakaraka", "Amatyakaraka", "Bhratrikaraka", "Matrikaraka", "Putrakaraka", "Gnatikaraka", "Darakaraka"]
SIGN_LORDS = {"Aries": "Mars", "Taurus": "Venus", "Gemini": "Mercury", "Cancer": "Moon", "Leo": "Sun", "Virgo": "Mercury", "Libra": "Venus", "Scorpio": "Mars", "Sagittarius": "Jupiter", "Capricorn": "Saturn", "Aquarius": "Saturn", "Pisces": "Jupiter"}
VIMSHOPAKA_CLASSICAL_PLANETS = ("Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn")
VIMSHOPAKA_OWN_SIGNS = {
    "Sun": {"Leo"}, "Moon": {"Cancer"}, "Mars": {"Aries", "Scorpio"},
    "Mercury": {"Gemini", "Virgo"}, "Jupiter": {"Sagittarius", "Pisces"},
    "Venus": {"Taurus", "Libra"}, "Saturn": {"Capricorn", "Aquarius"},
}
VIMSHOPAKA_NATURAL_FRIENDS = {
    "Sun": {"Moon", "Mars", "Jupiter"}, "Moon": {"Sun", "Mercury"},
    "Mars": {"Sun", "Moon", "Jupiter"}, "Mercury": {"Sun", "Venus"},
    "Jupiter": {"Sun", "Moon", "Mars"}, "Venus": {"Mercury", "Saturn"},
    "Saturn": {"Mercury", "Venus"},
}
VIMSHOPAKA_NATURAL_ENEMIES = {
    "Sun": {"Venus", "Saturn"}, "Moon": set(), "Mars": {"Mercury"},
    "Mercury": {"Moon"}, "Jupiter": {"Mercury", "Venus"},
    "Venus": {"Sun", "Moon"}, "Saturn": {"Sun", "Moon", "Mars"},
}


@lru_cache(maxsize=1)
def _vimshopaka_rule_pack() -> dict:
    """Load the declared 16-varga Vimshopaka rule pack."""
    path = Path(__file__).with_name("rule_packs") / "vimshopaka_shodashavarga_v1.json"
    rule_pack = json.loads(path.read_text(encoding="utf-8"))
    weights = [float(chart["weight"]) for chart in rule_pack["charts"]]
    if len(rule_pack["charts"]) != 16 or round(sum(weights), 6) != float(rule_pack["scale_max"]):
        raise RuntimeError("Vimshopaka Shodashavarga rule pack must contain 16 charts totalling 20 points")
    return rule_pack
DIVISIONAL_CHART_META = {
    "D1_rashi": {"label": "Rashi", "topics": ["overall life and personality"], "birth_time_sensitivity": "standard"},
    "D2_hora": {"label": "Hora", "topics": ["wealth and financial resources"], "birth_time_sensitivity": "standard"},
    "D3_drekkana": {"label": "Drekkana", "topics": ["siblings and courage"], "birth_time_sensitivity": "standard"},
    "D4_chaturthamsha": {"label": "Chaturthamsha", "topics": ["property and fortune"], "birth_time_sensitivity": "moderate"},
    "D7_saptamsa": {"label": "Saptamsa", "topics": ["children"], "birth_time_sensitivity": "moderate"},
    "D9_navamsa": {"label": "Navamsa", "topics": ["marriage, dharma and planetary strength"], "birth_time_sensitivity": "moderate"},
    "D10_dashamsa": {"label": "Dashamsa", "topics": ["career and profession"], "birth_time_sensitivity": "moderate"},
    "D12_dwadashamsha": {"label": "Dwadashamsha", "topics": ["parents and ancestry"], "birth_time_sensitivity": "moderate"},
    "D16_shodashamsha": {"label": "Shodashamsha", "topics": ["vehicles and comforts"], "birth_time_sensitivity": "high"},
    "D20_vimshamsha": {"label": "Vimshamsha", "topics": ["spirituality"], "birth_time_sensitivity": "very_high", "use_mode": "detailed_cross_check"},
    "D24_siddhamsha": {"label": "Siddhamsha", "topics": ["education and knowledge"], "birth_time_sensitivity": "high"},
    "D27_bhamsa": {"label": "Bhamsa", "topics": ["strengths and weaknesses"], "birth_time_sensitivity": "very_high", "use_mode": "detailed_cross_check"},
    "D30_trimshamsha": {"label": "Trimshamsha", "topics": ["adversities"], "birth_time_sensitivity": "high"},
    "D40_khavedamsha": {"label": "Khavedamsha", "topics": ["auspicious and inauspicious influences"], "birth_time_sensitivity": "very_high", "use_mode": "detailed_cross_check"},
    "D45_akshavedamsha": {"label": "Akshavedamsha", "topics": ["character and inherited influences"], "birth_time_sensitivity": "very_high", "use_mode": "detailed_cross_check"},
    "D60_shashtiamsha": {"label": "Shashtiamsha", "topics": ["subtle karmic interpretations"], "birth_time_sensitivity": "extreme", "use_mode": "expert_cross_check"},
}


def _navamsa_sign(longitude: float) -> tuple[int, int]:
    """Classical D9 sign start rules for movable, fixed and dual signs."""
    sign = int(longitude % 360 // 30)
    part = min(8, int((longitude % 30) / (30 / 9)))
    start = sign if sign % 3 == 0 else (sign + 8) % 12 if sign % 3 == 1 else (sign + 4) % 12
    return (start + part) % 12, part + 1


def _saptamsa_sign(longitude: float) -> tuple[int, int]:
    """Classical D7 sign start rule: odd signs start from themselves, even from the seventh."""
    sign = int(longitude % 360 // 30)
    part = min(6, int((longitude % 30) / (30 / 7)))
    start = sign if sign % 2 == 0 else (sign + 6) % 12
    return (start + part) % 12, part + 1


def _dashamsa_sign(longitude: float) -> tuple[int, int]:
    """Classical D10 sign start rule: odd signs start from themselves, even from the ninth."""
    sign = int(longitude % 360 // 30)
    part = min(9, int((longitude % 30) / 3))
    start = sign if sign % 2 == 0 else (sign + 8) % 12
    return (start + part) % 12, part + 1


def _hora_sign(longitude: float) -> tuple[int, int]:
    """D2 Hora: odd signs run Sun then Moon; even signs run Moon then Sun."""
    sign = int(longitude % 360 // 30)
    part = min(1, int((longitude % 30) / 15))
    sun_hora, moon_hora = 4, 3  # Leo and Cancer
    target = (sun_hora, moon_hora)[part] if sign % 2 == 0 else (moon_hora, sun_hora)[part]
    return target, part + 1


def _drekkana_sign(longitude: float) -> tuple[int, int]:
    """D3 Drekkana: sign itself, fifth and ninth from the natal sign."""
    sign = int(longitude % 360 // 30)
    part = min(2, int((longitude % 30) / 10))
    return (sign + (0, 4, 8)[part]) % 12, part + 1


def _chaturthamsha_sign(longitude: float) -> tuple[int, int]:
    """D4: four equal parts starting from the natal sign, fourth, seventh, tenth."""
    sign = int(longitude % 360 // 30)
    part = min(3, int((longitude % 30) / 7.5))
    return (sign + 3 * part) % 12, part + 1


def _dwadashamsha_sign(longitude: float) -> tuple[int, int]:
    """D12: twelve equal parts beginning from the natal sign."""
    sign = int(longitude % 360 // 30)
    part = min(11, int((longitude % 30) / 2.5))
    return (sign + part) % 12, part + 1


def _shodashamsha_sign(longitude: float) -> tuple[int, int]:
    """D16: movable/fixed/dual signs start from Aries/Leo/Sagittarius."""
    sign = int(longitude % 360 // 30)
    part = min(15, int((longitude % 30) / (30 / 16)))
    start = 0 if sign % 3 == 0 else 4 if sign % 3 == 1 else 8
    return (start + part) % 12, part + 1


def _vimshamsha_sign(longitude: float) -> tuple[int, int]:
    """D20: movable/fixed/dual signs start from Aries/Sagittarius/Leo."""
    sign = int(longitude % 360 // 30)
    part = min(19, int((longitude % 30) / (30 / 20)))
    start = 0 if sign % 3 == 0 else 8 if sign % 3 == 1 else 4
    return (start + part) % 12, part + 1


def _siddhamsha_sign(longitude: float) -> tuple[int, int]:
    """D24: odd signs start from Leo and even signs start from Cancer."""
    sign = int(longitude % 360 // 30)
    part = min(23, int((longitude % 30) / (30 / 24)))
    start = 4 if sign % 2 == 0 else 3
    return (start + part) % 12, part + 1


def _bhamsa_sign(longitude: float) -> tuple[int, int]:
    """D27: fire/earth/air/water signs start from Aries/Cancer/Libra/Capricorn."""
    sign = int(longitude % 360 // 30)
    part = min(26, int((longitude % 30) / (30 / 27)))
    start = (0, 3, 6, 9)[sign % 4]
    return (start + part) % 12, part + 1


def _trimshamsha_sign(longitude: float) -> tuple[int, int]:
    """D30 Parashari unequal division using the declared odd/even sign sequence."""
    sign = int(longitude % 360 // 30)
    degree = longitude % 30
    # (segment width, target sign). The target signs follow the conventional
    # Parashari Trimshamsha mapping; this is intentionally not a uniform 30th.
    segments = (
        ((5, 0), (5, 10), (8, 8), (7, 2), (5, 6))
        if sign % 2 == 0
        else ((5, 1), (7, 5), (8, 11), (5, 9), (5, 7))
    )
    cursor = 0.0
    for index, (width, target) in enumerate(segments):
        cursor += width
        if degree < cursor or index == len(segments) - 1:
            return target, index + 1
    raise RuntimeError("Trimshamsha segment resolution failed")


def _khavedamsha_sign(longitude: float) -> tuple[int, int]:
    """D40: odd signs start from Aries and even signs start from Libra."""
    sign = int(longitude % 360 // 30)
    part = min(39, int((longitude % 30) / (30 / 40)))
    start = 0 if sign % 2 == 0 else 6
    return (start + part) % 12, part + 1


def _akshavedamsha_sign(longitude: float) -> tuple[int, int]:
    """D45: movable/fixed/dual signs start from Aries/Leo/Sagittarius."""
    sign = int(longitude % 360 // 30)
    part = min(44, int((longitude % 30) / (30 / 45)))
    start = 0 if sign % 3 == 0 else 4 if sign % 3 == 1 else 8
    return (start + part) % 12, part + 1


def _shashtiamsha_sign(longitude: float) -> tuple[int, int]:
    """D60: sixty equal parts counted forward from the occupied natal sign."""
    sign = int(longitude % 360 // 30)
    part = min(59, int((longitude % 30) / 0.5))
    return (sign + part) % 12, part + 1


def _divisional_longitude(longitude: float, divisor: int, sign_part: tuple[int, int]) -> float:
    """Return a display longitude consistent with a selected divisional sign.

    The intra-sign degree is retained only for a stable chart layout; the
    selected sign and whole-sign house are the facts used by the chat layer.
    """
    sign, _ = sign_part
    return sign * 30 + ((longitude % 30) * divisor) % 30


def _jaimini_aspected_signs(sign: int) -> list[int]:
    movable, fixed, dual = {0, 3, 6, 9}, {1, 4, 7, 10}, {2, 5, 8, 11}
    if sign in movable:
        return sorted(fixed - {(sign + 1) % 12})
    if sign in fixed:
        return sorted(movable - {(sign - 1) % 12})
    return sorted(dual - {sign})


def jaimini(request: JaiminiRequest, settings: Settings) -> dict:
    """Return transparent Jaimini sign-based facts using a seven-karaka rule pack."""
    _, jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    ascendant = swe.houses_ex(jd, request.latitude, request.longitude, b"W", swe.FLG_SIDEREAL)[1][0] % 360
    planets = _positions(jd, True)
    position = {planet.name: planet.longitude for planet in planets}
    karaka_planets = [planet for planet in planets if planet.name in {"Sun", "Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn"}]
    ranked = sorted(karaka_planets, key=lambda planet: (planet.longitude % 30, planet.longitude), reverse=True)
    karakas = [{"karaka": CHARA_KARAKAS[index], "planet": planet.name, "sign": planet.sign, "longitude": round(planet.longitude, 6), "degrees_in_sign": round(planet.longitude % 30, 6)} for index, planet in enumerate(ranked)]
    atmakaraka = ranked[0]
    karakamsha_index, navamsa_part = _navamsa_sign(atmakaraka.longitude)
    asc_sign = int(ascendant // 30)
    asc_sign_name = SIGNS[asc_sign]
    lagna_lord = SIGN_LORDS[asc_sign_name]
    lord_sign = int(position[lagna_lord] // 30)
    arudha_index = (lord_sign + (lord_sign - asc_sign) % 12) % 12
    if arudha_index in {asc_sign, (asc_sign + 6) % 12}:
        arudha_index = (arudha_index + 9) % 12
    sign_planets: dict[int, list[str]] = {index: [] for index in range(12)}
    for planet in planets:
        sign_planets[int(planet.longitude // 30)].append(planet.name)
    aspects = [{"from_sign": SIGNS[sign], "aspected_signs": [SIGNS[target] for target in _jaimini_aspected_signs(sign)], "aspecting_planets": names, "receiving_planets": [planet for target in _jaimini_aspected_signs(sign) for planet in sign_planets[target]]} for sign, names in sign_planets.items() if names]
    direction = 1 if asc_sign % 2 == 0 else -1
    cursor = request.birth_datetime.replace(tzinfo=ZoneInfo(request.timezone))
    periods = []
    elapsed_years = 0.0
    for offset in range(12):
        sign = (asc_sign + direction * offset) % 12
        lord = SIGN_LORDS[SIGNS[sign]]
        lord_position_sign = int(position[lord] // 30)
        distance = (lord_position_sign - sign) % 12 if direction == 1 else (sign - lord_position_sign) % 12
        years = 12 if distance == 0 else distance
        start, end = cursor, cursor + timedelta(days=years * DASHA_YEAR_DAYS)
        periods.append({"sign": SIGNS[sign], "lord": lord, "years": years, "start": start.isoformat(), "end": end.isoformat()})
        cursor, elapsed_years = end, elapsed_years + years
        if elapsed_years >= request.years:
            break
    return {
        "ayanamsa": "Lahiri", "chara_karakas": karakas,
        "karakamsha": {"atmakaraka": atmakaraka.name, "sign": SIGNS[karakamsha_index], "navamsa_part": navamsa_part, "method": "Atmakaraka placed by classical D9 sign-start rules"},
        "arudha_lagna": {"sign": SIGNS[arudha_index], "lagna_sign": asc_sign_name, "lord": lagna_lord, "lord_sign": SIGNS[lord_sign], "method": "Count Lagna to its sign lord and the same distance onward; apply the 1st/7th exception to the 10th."},
        "jaimini_aspects": aspects,
        "chara_dasha_periods": periods,
        "rule_pack": {"chara_karakas": "Seven-karaka system; Rahu is excluded.", "jaimini_aspects": "Movable signs aspect non-adjacent fixed signs; fixed signs aspect non-adjacent movable signs; dual signs aspect other dual signs.", "chara_dasha": "Baseline sign-dasha sequence starts from Lagna. Odd-sign Lagnas progress zodiacally and even-sign Lagnas reverse; each sign duration is the directional distance to its classical sign lord (same-sign lord = 12 years)."},
        "explanatory_pack": jaimini_pack(),
        "notice": "Jaimini systems have lineage-specific variants. This factual rule pack displays its selected rules and should be reviewed against the user's tradition before professional use.",
    }


def _wrap_angle(value: float) -> float:
    return (value + 180) % 360 - 180


def _solar_return_jd(request: VarshaphalRequest, settings: Settings, natal_sun: float, target_year: int) -> float:
    """Solve the Lahiri sidereal Sun return near the native calendar anniversary."""
    try:
        anniversary = request.birth_datetime.replace(year=target_year)
    except ValueError:  # Feb 29 profiles return on Feb 28 in non-leap years.
        anniversary = request.birth_datetime.replace(year=target_year, month=2, day=28)
    jd = _at_datetime_jd(anniversary, request.timezone, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    for _ in range(8):
        values = swe.calc_ut(jd, swe.SUN, flags)[0]
        difference = _wrap_angle(values[0] - natal_sun)
        speed = values[3]
        if abs(difference) < 0.00001 or abs(speed) < 0.00001:
            break
        jd -= difference / speed
    return jd


def _mudda_dasha(request: VarshaphalRequest, settings: Settings, start: datetime, end: datetime, natal_moon: float) -> list[dict]:
    nak_index = int(natal_moon // NAKSHATRA_SPAN)
    elapsed = (natal_moon % NAKSHATRA_SPAN) / NAKSHATRA_SPAN
    lord_index, first, cursor = nak_index % 9, True, start
    periods = []
    while cursor < end:
        proportion = VIMSHOTTARI_YEARS[lord_index] / 120
        days = DASHA_YEAR_DAYS * proportion * (1 - elapsed if first else 1)
        period_end = min(end, cursor + timedelta(days=days))
        periods.append({"lord": VIMSHOTTARI_LORDS[lord_index], "start": cursor.isoformat(), "end": period_end.isoformat(), "days": round((period_end - cursor).total_seconds() / 86400, 3)})
        cursor, lord_index, first = period_end, (lord_index + 1) % 9, False
    return periods


def varshaphal(request: VarshaphalRequest, settings: Settings) -> dict:
    """Compute a factual Lahiri solar-return / Tajika baseline for the selected year."""
    utc, natal_jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    target_year = request.year or datetime.now(ZoneInfo(request.timezone)).year
    natal_planets = _positions(natal_jd, True)
    natal_sun = next(planet.longitude for planet in natal_planets if planet.name == "Sun")
    natal_moon = next(planet.longitude for planet in natal_planets if planet.name == "Moon")
    return_jd = _solar_return_jd(request, settings, natal_sun, target_year)
    return_local = _jd_to_local(return_jd, request.timezone)
    next_return_jd = _solar_return_jd(request, settings, natal_sun, target_year + 1)
    next_return_local = _jd_to_local(next_return_jd, request.timezone)
    return_asc = swe.houses_ex(return_jd, request.latitude, request.longitude, b"W", swe.FLG_SIDEREAL)[1][0] % 360
    return_planets = _positions(return_jd, True)
    by_name = {planet.name: planet for planet in return_planets}
    natal_asc = swe.houses_ex(natal_jd, request.latitude, request.longitude, b"W", swe.FLG_SIDEREAL)[1][0] % 360
    age = target_year - request.birth_datetime.year
    muntha_sign_index = (int(natal_asc // 30) + age) % 12
    muntha_lord = SIGN_LORDS[SIGNS[muntha_sign_index]]
    return_lagna_lord = SIGN_LORDS[SIGNS[int(return_asc // 30)]]
    candidate_names = list(dict.fromkeys([return_lagna_lord, muntha_lord, "Sun", "Moon"]))
    candidates = []
    for priority, name in enumerate(candidate_names):
        house = _whole_sign_house(by_name[name].longitude, return_asc)
        score = 3 if house in {1, 4, 7, 10} else 2 if house in {5, 9} else 1
        candidates.append({"planet": name, "house": house, "score": score, "priority": priority})
    varshesha = sorted(candidates, key=lambda item: (-item["score"], item["priority"]))[0]
    aspects = []
    for index, first in enumerate(return_planets):
        for second in return_planets[index + 1:]:
            separation = min(abs(first.longitude - second.longitude) % 360, 360 - (abs(first.longitude - second.longitude) % 360))
            for name, angle, relation in [("conjunction", 0, "neutral"), ("sextile", 60, "supportive"), ("square", 90, "challenging"), ("trine", 120, "supportive"), ("opposition", 180, "challenging")]:
                orb = abs(separation - angle)
                if orb <= 5:
                    aspects.append({"first": first.name, "second": second.name, "aspect": name, "relation": relation, "orb": round(orb, 2)})
    return {
        "year": target_year,
        "varsha_pravesh": {"local_datetime": return_local.isoformat(), "ascendant_sign": SIGNS[int(return_asc // 30)], "sun_longitude": round(natal_sun, 6), "birth_utc": utc.isoformat()},
        "muntha": {"sign": SIGNS[muntha_sign_index], "lord": muntha_lord, "age_completed": age, "lord_return_house": _whole_sign_house(by_name[muntha_lord].longitude, return_asc)},
        "varshesha": {**varshesha, "candidates": candidates, "method": "Highest angular/trinal house score among return Lagna lord, Munthesha, Sun and Moon; ties follow candidate order."},
        "tajika_aspects": aspects,
        "mudda_dasha": _mudda_dasha(request, settings, return_local, next_return_local, natal_moon),
        "rule_pack": {"varsha_pravesh": "Exact Lahiri sidereal Sun longitude return solved iteratively with Swiss Ephemeris.", "muntha": "Natal whole-sign Lagna advanced one sign per completed solar year.", "tajika_aspects": "Configured 5° geometric orb for conjunction, sextile, square, trine and opposition; applying/separating and full Tajika yogas are not inferred.", "mudda_dasha": "Annual Vimshottari proportion scaled to one tropical year, beginning from the natal Moon nakshatra balance."},
        "notice": "Tajika and Varshaphal methods have regional rule variations. This tool exposes a deterministic baseline and its assumptions; it is not a guarantee or a complete professional judgement.",
    }


def _date_to_jd(day: date, timezone: str) -> float:
    local = datetime.combine(day, datetime.min.time(), tzinfo=ZoneInfo(timezone))
    utc = local.astimezone(ZoneInfo("UTC"))
    return swe.julday(utc.year, utc.month, utc.day, utc.hour + utc.minute / 60)


def _jd_to_local(julian_day: float, timezone: str) -> datetime:
    year, month, day, hour = swe.revjul(julian_day)
    utc = datetime(year, month, day, tzinfo=ZoneInfo("UTC")) + timedelta(hours=hour)
    return utc.astimezone(ZoneInfo(timezone))


def _sun_event(day: date, request: CalendarRequest, rise: bool) -> datetime:
    start = _date_to_jd(day, request.timezone)
    flags = swe.CALC_RISE if rise else swe.CALC_SET
    result, times = swe.rise_trans(start, swe.SUN, flags | swe.BIT_DISC_CENTER, (request.longitude, request.latitude, 0))
    if result < 0:
        # Polar regions can have no daily rise/set. This explicit fallback keeps
        # the calendar usable while marking the approximation in provenance.
        return datetime.combine(day, datetime.min.time(), tzinfo=ZoneInfo(request.timezone)) + timedelta(hours=6 if rise else 18)
    return _jd_to_local(times[0], request.timezone)


def _panchang_positions(day: date, request: CalendarRequest) -> tuple[float, float]:
    jd = _date_to_jd(day, request.timezone)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL
    return swe.calc_ut(jd, swe.SUN, flags)[0][0] % 360, swe.calc_ut(jd, swe.MOON, flags)[0][0] % 360


def _panchang_factors_at(moment: datetime) -> dict[str, int | str]:
    """Calculate tithi and Nakshatra at an exact local civil moment."""
    utc = moment.astimezone(ZoneInfo("UTC"))
    jd = swe.julday(
        utc.year,
        utc.month,
        utc.day,
        utc.hour + utc.minute / 60 + utc.second / 3600 + utc.microsecond / 3_600_000_000,
    )
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL
    sun = swe.calc_ut(jd, swe.SUN, flags)[0][0] % 360
    moon = swe.calc_ut(jd, swe.MOON, flags)[0][0] % 360
    tithi_number = int(((moon - sun) % 360) // 12) + 1
    return {
        "tithi_number": tithi_number,
        "tithi_day": ((tithi_number - 1) % 15) + 1,
        "nakshatra": NAKSHATRAS[int(moon // NAKSHATRA_SPAN)],
    }


def _event_window_screen(event: str, start: datetime, end: datetime) -> tuple[bool, dict[str, int | str], list[str], int]:
    """Apply the declared event pack at both ends of a proposed time slot."""
    rules = MUHURAT_EVENT_RULES[event]
    # A tithi or Nakshatra changing inside a Choghadiya interval makes the
    # whole interval unsuitable for this conservative baseline.  Checking one
    # second before its end keeps the half-open [start, end) interval precise.
    end_probe = end - timedelta(seconds=1)
    start_factors = _panchang_factors_at(start)
    end_factors = _panchang_factors_at(end_probe)
    weekday = start.weekday()
    stable_tithi = start_factors["tithi_number"] == end_factors["tithi_number"]
    stable_nakshatra = start_factors["nakshatra"] == end_factors["nakshatra"]
    checks = {
        "weekday": weekday in rules["weekdays"],
        "tithi": stable_tithi and start_factors["tithi_day"] in rules["tithis"],
        "nakshatra": stable_nakshatra and start_factors["nakshatra"] in rules["nakshatras"],
    }
    rejected = [name for name, accepted in checks.items() if not accepted]
    score = (
        20 * int(start_factors["nakshatra"] in rules["preferred_nakshatras"])
        + 10 * int(weekday in rules["preferred_weekdays"])
        + int(start_factors["tithi_day"] in {2, 3, 5, 10, 11, 13})
    )
    factors: dict[str, int | str] = {
        "weekday": weekday,
        "tithi_number": int(start_factors["tithi_number"]),
        "tithi_day": int(start_factors["tithi_day"]),
        "nakshatra": str(start_factors["nakshatra"]),
    }
    return not rejected, factors, rejected, score


def _next_eclipses(day: date, timezone: str) -> list[dict]:
    """Return the next global solar/lunar events when supported by ephemeris data."""
    jd = _date_to_jd(day, timezone)
    events = []
    for kind, finder in (("solar", swe.sol_eclipse_when_glob), ("lunar", swe.lun_eclipse_when)):
        try:
            flags, times = finder(jd)
            if flags:
                events.append({"type": kind, "peak": _jd_to_local(times[0], timezone).isoformat(), "visibility": "Global event; local visibility is not calculated in this starter."})
        except Exception:
            # Some minimal ephemeris installations omit eclipse search data.
            continue
    return events


def panchang(request: CalendarRequest) -> dict:
    sun, moon = _panchang_positions(request.date, request)
    phase = (moon - sun) % 360
    tithi_number = int(phase // 12) + 1
    nakshatra_index = int(moon // NAKSHATRA_SPAN)
    yoga_index = int(((sun + moon) % 360) // NAKSHATRA_SPAN)
    sunrise = _sun_event(request.date, request, True)
    sunset = _sun_event(request.date, request, False)
    next_sunrise = _sun_event(request.date + timedelta(days=1), request, True)
    daylight = (sunset - sunrise) / 8
    nighttime = (next_sunrise - sunset) / 8
    weekday = request.date.weekday()
    labels = CHOGHADIYA[weekday]
    day_windows = [{"name": name, "start": (sunrise + daylight * index).isoformat(), "end": (sunrise + daylight * (index + 1)).isoformat(), "favourable": name in FAVOURABLE} for index, name in enumerate(labels)]
    # Night labels progress by one weekday's cycle after sunset.
    night_labels = CHOGHADIYA[(weekday + 1) % 7]
    night_windows = [{"name": name, "start": (sunset + nighttime * index).isoformat(), "end": (sunset + nighttime * (index + 1)).isoformat(), "favourable": name in FAVOURABLE} for index, name in enumerate(night_labels)]
    rahu_start = sunrise + daylight * (RAHU_SEGMENTS[(weekday + 1) % 7] - 1)
    return {
        "date": request.date.isoformat(), "timezone": request.timezone, "sunrise": sunrise.isoformat(), "sunset": sunset.isoformat(),
        "tithi": {"number": tithi_number, "paksha": "Shukla" if tithi_number <= 15 else "Krishna", "name": f"Tithi {((tithi_number - 1) % 15) + 1}"},
        "nakshatra": NAKSHATRAS[nakshatra_index], "yoga": yoga_index + 1,
        "rahu_kaal": {"start": rahu_start.isoformat(), "end": (rahu_start + daylight).isoformat()},
        "choghadiya": {"day": day_windows, "night": night_windows},
        "eclipse_alerts": _next_eclipses(request.date, request.timezone),
        "provenance": {"ayanamsa": "Lahiri", "sunrise_method": "Swiss Ephemeris rise/set; civil fallback at polar latitudes"},
    }


def _event_specific_window(
    event: str,
    window: dict,
    rahu: dict,
    calendar: dict,
) -> dict | None:
    """Return a fully screened event window or ``None`` with no hidden fallback."""
    if window["name"] not in EVENT_FAVOURABLE[event]:
        return None
    if not (window["end"] <= rahu["start"] or window["start"] >= rahu["end"]):
        return None
    start = datetime.fromisoformat(window["start"])
    end = datetime.fromisoformat(window["end"])
    accepted, factors, _, event_score = _event_window_screen(event, start, end)
    if not accepted:
        return None
    tithi_number = int(factors["tithi_number"])
    return {
        "date": start.date().isoformat(),
        "start": window["start"],
        "end": window["end"],
        "name": window["name"],
        "choghadiya": window["name"],
        "tithi": {
            "number": tithi_number,
            "paksha": "Shukla" if tithi_number <= 15 else "Krishna",
            "name": f"Tithi {factors['tithi_day']}",
        },
        "nakshatra": factors["nakshatra"],
        "yoga": calendar["yoga"],
        "event_score": event_score,
        "rules": [
            "event-favourable Choghadiya",
            "outside Rahu Kaal",
            "event-specific weekday, tithi and Nakshatra screen",
        ],
    }


def panchang_month(request: CalendarMonthRequest) -> dict:
    """Return a location-aware monthly Panchang with transparent Muhurat availability."""
    start = request.month
    next_month = date(start.year + (start.month == 12), 1 if start.month == 12 else start.month + 1, 1)
    days = []
    cursor = start
    while cursor < next_month:
        daily = panchang(CalendarRequest(date=cursor, timezone=request.timezone, latitude=request.latitude, longitude=request.longitude))
        rahu = daily["rahu_kaal"]
        favourable = [
            screened for window in daily["choghadiya"]["day"]
            if (screened := _event_specific_window(request.event, window, rahu, daily)) is not None
        ]
        days.append({
            "date": cursor.isoformat(), "weekday": cursor.strftime("%A"), "tithi": daily["tithi"], "nakshatra": daily["nakshatra"], "yoga": daily["yoga"],
            "sunrise": daily["sunrise"], "sunset": daily["sunset"], "rahu_kaal": rahu, "choghadiya": daily["choghadiya"],
            "muhurat_windows": favourable, "muhurat_available": bool(favourable),
        })
        cursor += timedelta(days=1)
    return {
        "month": start.isoformat(), "timezone": request.timezone, "event": request.event, "days": days,
        "request": {"timezone": request.timezone, "latitude": request.latitude, "longitude": request.longitude, "event": request.event},
        "notice": "Muhurat highlights use declared event-specific weekday, tithi and Nakshatra screens, event-favourable Choghadiya, and Rahu Kaal exclusion. Regional Panchang and family tradition rules are not included.",
    }


def vimshottari_dasha(request: DashaRequest, settings: Settings) -> dict:
    _, jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    moon = swe.calc_ut(jd, swe.MOON, swe.FLG_SWIEPH | swe.FLG_SIDEREAL)[0][0] % 360
    nak_index = int(moon // NAKSHATRA_SPAN)
    elapsed = (moon % NAKSHATRA_SPAN) / NAKSHATRA_SPAN
    start_lord_index = nak_index % 9
    cursor = request.birth_datetime.replace(tzinfo=ZoneInfo(request.timezone))
    periods = []
    remaining_years = request.years
    index = start_lord_index
    first = True
    while remaining_years > 0:
        full_years = VIMSHOTTARI_YEARS[index]
        years = full_years * (1 - elapsed) if first else full_years
        end = cursor + timedelta(days=years * DASHA_YEAR_DAYS)
        antars = []
        antar_cursor = cursor
        for offset in range(9):
            sub_index = (index + offset) % 9
            sub_days = (end - cursor).total_seconds() / 86400 * VIMSHOTTARI_YEARS[sub_index] / 120
            sub_end = antar_cursor + timedelta(days=sub_days)
            antars.append({"lord": VIMSHOTTARI_LORDS[sub_index], "start": antar_cursor.isoformat(), "end": sub_end.isoformat()})
            antar_cursor = sub_end
        periods.append({"lord": VIMSHOTTARI_LORDS[index], "start": cursor.isoformat(), "end": end.isoformat(), "antardashas": antars})
        remaining_years -= years
        cursor, index, first = end, (index + 1) % 9, False
    return {"moon": {"longitude": round(moon, 6), "nakshatra": NAKSHATRAS[nak_index], "birth_dasha_lord": VIMSHOTTARI_LORDS[start_lord_index], "elapsed_fraction": round(elapsed, 8)}, "year_basis_days": DASHA_YEAR_DAYS, "periods": periods, "notice": "Timeline is deterministic from the selected Vimshottari year basis; interpretations remain optional."}


def _at_datetime_jd(value: datetime, timezone: str, settings: Settings) -> float:
    local = value.replace(tzinfo=ZoneInfo(timezone))
    utc = local.astimezone(ZoneInfo("UTC"))
    swe.set_ephe_path(str(settings.ephemeris_path))
    return swe.julday(utc.year, utc.month, utc.day, utc.hour + utc.minute / 60 + utc.second / 3600)


def gochar(request: TransitRequest, settings: Settings) -> dict:
    """Compare current sidereal planets to natal positions, without interpretation claims."""
    _, natal_jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    moment = request.transit_datetime or datetime.now(ZoneInfo(request.timezone)).replace(tzinfo=None)
    transit_jd = _at_datetime_jd(moment, request.timezone, settings)
    natal = _positions(natal_jd, True)
    transit = _positions(transit_jd, True)
    natal_asc = swe.houses_ex(natal_jd, request.latitude, request.longitude, b"W", swe.FLG_SIDEREAL)[1][0] % 360
    # Request longitude speed explicitly.  Without this Swiss Ephemeris can
    # return a zero-filled speed slot, which makes retrograde state unreliable.
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    rows = []
    rahu_speed = swe.calc_ut(transit_jd, PLANETS["Rahu"], flags)[0][3]
    for body in transit:
        code = PLANETS.get(body.name)
        # Ketu is derived as the point opposite Rahu, so it has Rahu's motion.
        speed = rahu_speed if body.name == "Ketu" else swe.calc_ut(transit_jd, code, flags)[0][3]
        rows.append({"name": body.name, "longitude": body.longitude, "degrees_in_sign": round(body.longitude % 30, 4), "sign": body.sign, "house_from_lagna": _whole_sign_house(body.longitude, natal_asc), "speed_longitude_deg_day": round(speed, 6), "retrograde": speed < 0, "natal_sign": next(item.sign for item in natal if item.name == body.name)})
    natal_moon = next(item for item in natal if item.name == "Moon")
    transit_saturn = next(item for item in transit if item.name == "Saturn")
    moon_sign, saturn_sign = int(natal_moon.longitude // 30), int(transit_saturn.longitude // 30)
    sade_phase = {11: "Rising phase", 0: "Peak phase", 1: "Setting phase"}.get((saturn_sign - moon_sign) % 12, "Outside Sade Sati")
    contacts = []
    for moving in transit:
        for birth in natal:
            separation = min(abs(moving.longitude - birth.longitude) % 360, 360 - (abs(moving.longitude - birth.longitude) % 360))
            for name, angle, orb in [("conjunction", 0, 4), ("square", 90, 4), ("trine", 120, 4), ("opposition", 180, 4)]:
                if abs(separation - angle) <= orb:
                    contacts.append({"transit": moving.name, "natal": birth.name, "aspect": name, "orb": round(abs(separation - angle), 2)})
    return {"transit_local_datetime": moment.replace(tzinfo=ZoneInfo(request.timezone)).isoformat(), "ayanamsa": "Lahiri", "planets": rows, "sade_sati": {"natal_moon_sign": natal_moon.sign, "transit_saturn_sign": transit_saturn.sign, "phase": sade_phase}, "major_contacts": contacts, "notice": "Gochar shows astronomical positions and configured aspect geometry; it does not guarantee outcomes."}


def saturn_cycle_timeline(
    request: TransitRequest,
    settings: Settings,
    *,
    past_years: int = 9,
    future_years: int = 25,
    start_datetime: datetime | None = None,
    end_datetime: datetime | None = None,
) -> dict:
    """Calculate Sade Sati and Dhaiya intervals from sidereal Saturn signs.

    The intervals are determined from Swiss Ephemeris Lahiri positions, not
    from an approximate Saturn schedule.  A monthly scan is sufficient for
    Saturn's slow motion; every detected sign change is then narrowed to an
    hour-level boundary.  Retrograde re-entries are intentionally retained.
    """
    _, natal_jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL
    natal_moon_longitude = swe.calc_ut(natal_jd, swe.MOON, flags)[0][0] % 360
    natal_moon_index = int(natal_moon_longitude // 30)
    timezone = ZoneInfo(request.timezone)
    reference = request.transit_datetime or datetime.now(timezone).replace(tzinfo=None)
    reference = reference.replace(tzinfo=None)
    start = (start_datetime or (reference - timedelta(days=past_years * 366))).replace(tzinfo=None)
    finish = (end_datetime or (reference + timedelta(days=future_years * 366))).replace(tzinfo=None)
    if finish <= start:
        raise ValueError("Saturn-cycle timeline end must be after its start")

    def status_at(local_time: datetime) -> tuple[str, bool, int]:
        jd = _at_datetime_jd(local_time, request.timezone, settings)
        longitude = swe.calc_ut(jd, swe.SATURN, flags)[0][0] % 360
        saturn_index = int(longitude // 30)
        difference = (saturn_index - natal_moon_index) % 12
        phase = {11: "Rising phase", 0: "Peak phase", 1: "Setting phase"}.get(
            difference,
            "Outside Sade Sati",
        )
        return phase, difference in {3, 7}, saturn_index

    def boundary_after(before: datetime, after: datetime, prior: tuple[str, bool, int]) -> datetime:
        """Return the first hour whose Saturn-cycle state differs from ``prior``."""
        low, high = before, after
        while high - low > timedelta(hours=1):
            midpoint = low + (high - low) / 2
            if status_at(midpoint) == prior:
                low = midpoint
            else:
                high = midpoint
        rounded = high.replace(minute=0, second=0, microsecond=0)
        return rounded if rounded == high else rounded + timedelta(hours=1)

    intervals: list[dict] = []
    cursor = start
    current = status_at(cursor)
    interval_start = cursor
    while cursor < finish:
        next_cursor = min(cursor + timedelta(days=30), finish)
        next_status = status_at(next_cursor)
        if next_status != current:
            boundary = boundary_after(cursor, next_cursor, current)
            intervals.append({"start": interval_start, "end": boundary, "status": current})
            interval_start, current = boundary, status_at(boundary)
        cursor = next_cursor
    intervals.append({"start": interval_start, "end": finish, "status": current})

    def serialise(predicate, label) -> list[dict]:
        return [
            {
                "kind": label,
                "phase": item["status"][0] if label == "Sade Sati" else None,
                "saturn_sign": SIGNS[item["status"][2]],
                "start": item["start"].replace(tzinfo=timezone).isoformat(),
                "end": item["end"].replace(tzinfo=timezone).isoformat(),
            }
            for item in intervals
            if predicate(item["status"])
        ]

    sade_windows = serialise(lambda status: status[0] != "Outside Sade Sati", "Sade Sati")
    dhaiya_windows = serialise(lambda status: status[1], "Dhaiya")

    # Saturn can briefly cross a sign boundary and retrograde back.  For a
    # visitor-facing Dhaiya date range, such re-entry windows belong to the
    # same Saturn-in-sign period; showing a nine-day fragment would be
    # technically literal but practically misleading.  Keep raw windows for
    # auditability and expose a combined period for the chat response.
    dhaiya_cycles: list[dict] = []
    for window in dhaiya_windows:
        if dhaiya_cycles:
            previous_end = datetime.fromisoformat(str(dhaiya_cycles[-1]["end"]))
            next_start = datetime.fromisoformat(str(window["start"]))
            same_sign = dhaiya_cycles[-1]["saturn_sign"] == window["saturn_sign"]
            if same_sign and next_start - previous_end <= timedelta(days=400):
                dhaiya_cycles[-1]["end"] = window["end"]
                dhaiya_cycles[-1]["entries"] += 1
                continue
        dhaiya_cycles.append({
            "kind": "Dhaiya",
            "saturn_sign": window["saturn_sign"],
            "start": window["start"],
            "end": window["end"],
            "entries": 1,
        })

    # A visitor normally means the full three-sign Sade Sati cycle when they
    # ask "kab se kab tak", rather than only the current 2.5-year phase.
    # Keep the phase windows too, but expose joined consecutive phases as one
    # complete cycle.  A real retrograde exit is deliberately not joined.
    sade_cycles: list[dict] = []
    for window in sade_windows:
        if sade_cycles and sade_cycles[-1]["end"] == window["start"]:
            sade_cycles[-1]["end"] = window["end"]
            sade_cycles[-1]["phases"].append(window["phase"])
        else:
            sade_cycles.append({
                "kind": "Sade Sati",
                "start": window["start"],
                "end": window["end"],
                "phases": [window["phase"]],
            })
    current_phase, current_dhaiya, current_sign = status_at(reference)
    return {
        "reference_datetime": reference.replace(tzinfo=timezone).isoformat(),
        "natal_moon_sign": SIGNS[natal_moon_index],
        "current": {
            "saturn_sign": SIGNS[current_sign],
            "sade_sati_phase": current_phase,
            "dhaiya_active": current_dhaiya,
        },
        "sade_sati_windows": sade_windows,
        "sade_sati_cycles": sade_cycles,
        "dhaiya_windows": dhaiya_windows,
        "dhaiya_cycles": dhaiya_cycles,
        "precision_notice": "Sign-transition boundaries are scanned monthly and narrowed to the first local hour after the calculated sidereal sign change.",
    }


def planet_transit_timeline(
    request: TransitRequest,
    settings: Settings,
    planet_names: tuple[str, ...],
    *,
    past_years: int = 5,
    future_years: int = 5,
) -> dict:
    """Calculate current and next sidereal sign-transit date ranges.

    Jupiter, Saturn, Rahu and Ketu are evaluated directly from Swiss
    Ephemeris.  Ketu is derived as the point opposite the calculated Rahu
    node.  Raw ingress fragments are retained and nearby same-sign
    retrograde re-entries are combined for the visitor-facing date period.
    """
    valid_names = tuple(dict.fromkeys(name for name in planet_names if name in {"Jupiter", "Saturn", "Rahu", "Ketu"}))
    if not valid_names:
        return {"reference_datetime": None, "planets": {}}

    timezone = ZoneInfo(request.timezone)
    reference = (request.transit_datetime or datetime.now(timezone).replace(tzinfo=None)).replace(tzinfo=None)
    start = reference - timedelta(days=past_years * 366)
    finish = reference + timedelta(days=future_years * 366)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL

    def sign_at(planet_name: str, local_time: datetime) -> int:
        jd = _at_datetime_jd(local_time, request.timezone, settings)
        if planet_name == "Ketu":
            longitude = (swe.calc_ut(jd, PLANETS["Rahu"], flags)[0][0] + 180) % 360
        else:
            longitude = swe.calc_ut(jd, PLANETS[planet_name], flags)[0][0] % 360
        return int(longitude // 30)

    def boundary_after(planet_name: str, before: datetime, after: datetime, prior: int) -> datetime:
        low, high = before, after
        while high - low > timedelta(hours=1):
            midpoint = low + (high - low) / 2
            if sign_at(planet_name, midpoint) == prior:
                low = midpoint
            else:
                high = midpoint
        rounded = high.replace(minute=0, second=0, microsecond=0)
        return rounded if rounded == high else rounded + timedelta(hours=1)

    def timeline_for(planet_name: str) -> dict:
        # Seven days catches every sign ingress for these slow planets and
        # nodes while avoiding a costly daily scan for every chat request.
        scan_days = 7
        segments: list[dict] = []
        cursor = start
        current_sign = sign_at(planet_name, cursor)
        segment_start = cursor
        while cursor < finish:
            next_cursor = min(cursor + timedelta(days=scan_days), finish)
            next_sign = sign_at(planet_name, next_cursor)
            if next_sign != current_sign:
                boundary = boundary_after(planet_name, cursor, next_cursor, current_sign)
                segments.append({"sign": SIGNS[current_sign], "start": segment_start, "end": boundary})
                segment_start, current_sign = boundary, sign_at(planet_name, boundary)
            cursor = next_cursor
        segments.append({"sign": SIGNS[current_sign], "start": segment_start, "end": finish})

        raw_windows = [
            {
                "sign": item["sign"],
                "start": item["start"].replace(tzinfo=timezone).isoformat(),
                "end": item["end"].replace(tzinfo=timezone).isoformat(),
            }
            for item in segments
        ]
        cycles: list[dict] = []
        for window in raw_windows:
            if cycles:
                previous_end = datetime.fromisoformat(str(cycles[-1]["end"]))
                next_start = datetime.fromisoformat(str(window["start"]))
                if cycles[-1]["sign"] == window["sign"] and next_start - previous_end <= timedelta(days=400):
                    cycles[-1]["end"] = window["end"]
                    cycles[-1]["entries"] += 1
                    continue
            cycles.append({**window, "entries": 1})

        return {
            "current_sign": SIGNS[sign_at(planet_name, reference)],
            "raw_windows": raw_windows,
            "sign_cycles": cycles,
        }

    return {
        "reference_datetime": reference.replace(tzinfo=timezone).isoformat(),
        "planets": {name: timeline_for(name) for name in valid_names},
        "precision_notice": "Sign boundaries are scanned every seven days and narrowed to the first local hour after the calculated sidereal ingress.",
    }


def gochar_dashboard(request: GocharDashboardRequest, settings: Settings) -> dict:
    """Return a profile-based transit workspace for the next 7 or 30 local days.

    Ingresses are found in six-hour local-time scans.  This keeps the dashboard
    responsive while making the time precision explicit rather than claiming an
    exact ingress minute.
    """
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    moment = request.transit_datetime or datetime.now(ZoneInfo(request.timezone)).replace(tzinfo=None)
    current_request = request.model_copy(update={"transit_datetime": moment})
    current = gochar(current_request, settings)
    natal_moon_sign = str(current["sade_sati"]["natal_moon_sign"])
    natal_moon_index = SIGNS.index(natal_moon_sign)
    _, natal_jd = _utc_and_jd(request, settings)
    natal_asc = swe.houses_ex(natal_jd, request.latitude, request.longitude, b"W", swe.FLG_SIDEREAL)[1][0] % 360

    def positions_at(local_time: datetime) -> dict[str, object]:
        return {body.name: body for body in _positions(_at_datetime_jd(local_time, request.timezone, settings), True)}

    daily_overview = []
    for offset in range(request.range_days):
        day_time = (moment + timedelta(days=offset)).replace(hour=12, minute=0, second=0, microsecond=0)
        positions = positions_at(day_time)
        moon = positions["Moon"]
        saturn = positions["Saturn"]
        saturn_index = int(saturn.longitude // 30)
        phase = {11: "Rising phase", 0: "Peak phase", 1: "Setting phase"}.get((saturn_index - natal_moon_index) % 12, "Outside Sade Sati")
        daily_overview.append({
            "date": day_time.date().isoformat(),
            "moon_sign": moon.sign,
            "moon_house_from_lagna": _whole_sign_house(moon.longitude, natal_asc),
            "saturn_sign": saturn.sign,
            "sade_sati_phase": phase,
        })

    # A six-hour scan safely catches the Moon's sign changes and is transparent
    # about its precision. Each event is the first scan point after the ingress.
    previous = positions_at(moment)
    ingresses = []
    scan_time = moment
    for _ in range(request.range_days * 4):
        scan_time += timedelta(hours=6)
        next_positions = positions_at(scan_time)
        for name, body in next_positions.items():
            before = previous[name]
            if body.sign != before.sign:
                ingresses.append({
                    "planet": name,
                    "from_sign": before.sign,
                    "to_sign": body.sign,
                    "detected_local_datetime": scan_time.replace(tzinfo=ZoneInfo(request.timezone)).isoformat(),
                })
        previous = next_positions
    ingresses.sort(key=lambda event: str(event["detected_local_datetime"]))

    retrograde_planets = [
        {"name": planet["name"], "sign": planet["sign"], "speed_longitude_deg_day": planet["speed_longitude_deg_day"]}
        for planet in current["planets"]
        if planet["retrograde"]
    ]
    return {
        "range_days": request.range_days,
        "range_start": moment.date().isoformat(),
        "current": current,
        "retrograde_planets": retrograde_planets,
        "daily_overview": daily_overview,
        "upcoming_ingresses": ingresses,
        "ingress_precision": "First six-hour local scan after a sign change; not an exact ingress minute.",
        "notice": "This dashboard reports calculated sidereal positions and configured geometry only. It does not guarantee outcomes.",
    }


KP_EVENT_HOUSES = {
    "marriage": (2, 7, 11),
    "business": (2, 6, 10, 11),
    "children": (2, 5, 11),
    "travel": (3, 9, 12),
    "naming": (2, 5, 11),
    "property_purchase": (2, 4, 11),
    "education": (2, 4, 5, 9, 11),
}
WEEKDAY_LORDS = ("Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Sun")


def _kp_house(longitude: float, cusps: list[float]) -> int:
    """Assign a longitude to a Placidus cusp arc, retaining the cusp boundary rule."""
    for index, start in enumerate(cusps):
        end = cusps[(index + 1) % 12]
        if (longitude - start) % 360 <= (end - start) % 360:
            return index + 1
    return 12


def kp_studio(request: KPRequest, settings: Settings) -> dict:
    """Expose KP inputs and a bounded event-house rule pack without outcome claims."""
    _, natal_jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    raw_cusps, _ = swe.houses_ex(natal_jd, request.latitude, request.longitude, b"P", swe.FLG_SIDEREAL)
    cusp_longitudes = [value % 360 for value in raw_cusps]
    cusps = []
    for index, longitude in enumerate(cusp_longitudes):
        kp = _kp_sublord(longitude)
        cusps.append({"house": index + 1, "longitude": round(longitude, 6), "sign": SIGNS[int(longitude // 30)], "sign_lord": SIGN_LORDS[SIGNS[int(longitude // 30)]], **kp})
    planets = _positions(natal_jd, True)
    points = []
    for planet in planets:
        kp = _kp_sublord(planet.longitude)
        points.append({"name": planet.name, "longitude": planet.longitude, "sign": planet.sign, "sign_lord": SIGN_LORDS[planet.sign], "house": _kp_house(planet.longitude, cusp_longitudes), **kp})
    points.insert(0, {"name": "Ascendant", "longitude": cusps[0]["longitude"], "sign": cusps[0]["sign"], "house": 1, "nakshatra": cusps[0]["nakshatra"], "star_lord": cusps[0]["star_lord"], "sub_lord": cusps[0]["sub_lord"]})

    significators = []
    for point in points:
        name = point["name"]
        if name == "Ascendant":
            continue
        significators.append({
            "planet": name,
            "occupies_house": point["house"],
            "sign_lord_houses": [cusp["house"] for cusp in cusps if cusp["sign_lord"] == name],
            "star_lord_houses": [cusp["house"] for cusp in cusps if cusp["star_lord"] == name],
            "sub_lord_houses": [cusp["house"] for cusp in cusps if cusp["sub_lord"] == name],
        })

    now = datetime.now(ZoneInfo(request.timezone)).replace(tzinfo=None)
    current_jd = _at_datetime_jd(now, request.timezone, settings)
    current_asc = swe.houses_ex(current_jd, request.latitude, request.longitude, b"P", swe.FLG_SIDEREAL)[1][0] % 360
    current_moon = swe.calc_ut(current_jd, swe.MOON, swe.FLG_SWIEPH | swe.FLG_SIDEREAL)[0][0] % 360
    moon_kp = _kp_sublord(current_moon)
    roles = [
        {"role": "Day lord", "planet": WEEKDAY_LORDS[now.weekday()]},
        {"role": "Current Moon sign lord", "planet": SIGN_LORDS[SIGNS[int(current_moon // 30)]]},
        {"role": "Current Moon star lord", "planet": moon_kp["star_lord"]},
        {"role": "Current Moon sub lord", "planet": moon_kp["sub_lord"]},
        {"role": "Current ascendant sign lord", "planet": SIGN_LORDS[SIGNS[int(current_asc // 30)]]},
    ]
    ruling_planets = []
    for role in roles:
        existing = next((item for item in ruling_planets if item["planet"] == role["planet"]), None)
        if existing:
            existing["roles"].append(role["role"])
        else:
            ruling_planets.append({"planet": role["planet"], "roles": [role["role"]]})

    target_houses = KP_EVENT_HOUSES[request.event]
    target_house_set = set(target_houses)
    event_cusps = [cusp for cusp in cusps if cusp["house"] in target_houses]
    planet_points = {str(point["name"]): point for point in points if point["name"] != "Ascendant"}
    ruling_by_planet = {str(item["planet"]): item["roles"] for item in ruling_planets}

    # KP schools differ in their complete significator hierarchy. This declared
    # screen keeps every contribution visible instead of hiding it behind one
    # opaque "significator" label. Cusp sub-lord matches are weighted highest,
    # followed by occupation and star-lord links; the score ranks review order,
    # never predicts an event by itself.
    hierarchy_weights = {
        "cusp_sub_lord": 5,
        "occupation": 4,
        "cusp_star_lord": 3,
        "star_lord_occupation": 3,
        "star_lord_lordship": 2,
        "sign_lordship": 2,
        "planet_sub_lord_occupation": 1,
        "ruling_planet_overlap": 1,
    }
    ranked_significators = []
    for item in significators:
        name = str(item["planet"])
        point = planet_points[name]
        star = planet_points.get(str(point["star_lord"]))
        sub = planet_points.get(str(point["sub_lord"]))
        star_lord_sign_houses = [cusp["house"] for cusp in cusps if star and cusp["sign_lord"] == star["name"]]
        levels = [
            {"level": "cusp_sub_lord", "houses": item["sub_lord_houses"], "weight": hierarchy_weights["cusp_sub_lord"]},
            {"level": "occupation", "houses": [item["occupies_house"]], "weight": hierarchy_weights["occupation"]},
            {"level": "cusp_star_lord", "houses": item["star_lord_houses"], "weight": hierarchy_weights["cusp_star_lord"]},
            {"level": "star_lord_occupation", "houses": [star["house"]] if star else [], "weight": hierarchy_weights["star_lord_occupation"]},
            {"level": "star_lord_lordship", "houses": star_lord_sign_houses, "weight": hierarchy_weights["star_lord_lordship"]},
            {"level": "sign_lordship", "houses": item["sign_lord_houses"], "weight": hierarchy_weights["sign_lordship"]},
            {"level": "planet_sub_lord_occupation", "houses": [sub["house"]] if sub else [], "weight": hierarchy_weights["planet_sub_lord_occupation"]},
        ]
        for level in levels:
            level["target_house_hits"] = sorted(set(level["houses"]) & target_house_set)
        score = sum(level["weight"] * len(level["target_house_hits"]) for level in levels)
        roles = ruling_by_planet.get(name, [])
        if roles:
            levels.append({"level": "ruling_planet_overlap", "houses": [], "target_house_hits": [], "weight": hierarchy_weights["ruling_planet_overlap"], "roles": roles})
            score += hierarchy_weights["ruling_planet_overlap"] * len(roles)
        ranked_significators.append({
            **item,
            "sign_lord": point["sign_lord"],
            "star_lord": point["star_lord"],
            "sub_lord": point["sub_lord"],
            "hierarchy": levels,
            "event_score": score,
            "ruling_planet_roles": roles,
        })
    ranked_significators.sort(key=lambda item: (-item["event_score"], item["planet"]))
    for rank, item in enumerate(ranked_significators, start=1):
        item["rank"] = rank
    supporting = [item for item in ranked_significators if item["event_score"] > 0]
    cusp_decision_chains = [
        {
            "house": cusp["house"], "sign_lord": cusp["sign_lord"], "star_lord": cusp["star_lord"], "sub_lord": cusp["sub_lord"],
            "priority": "sub-lord > star-lord > sign-lord",
        }
        for cusp in event_cusps
    ]
    cards = [
        {"title": "Event house set", "detail": f"{request.event.replace('_', ' ').title()} baseline uses houses {', '.join(map(str, target_houses))}.", "rule": "The house set is a configurable study baseline, not a completed KP judgement."},
        {"title": "Cusp decision chain", "detail": "; ".join(f"H{cusp['house']}: {cusp['sub_lord']} > {cusp['star_lord']} > {cusp['sign_lord']}" for cusp in event_cusps), "rule": "Configured review priority is sub-lord, then star-lord, then sign-lord."},
        {"title": "Ranked significators", "detail": ", ".join(f"{item['planet']} ({item['event_score']})" for item in supporting) or "No planet matched this event baseline.", "rule": "Scores rank transparent rule hits for review; they do not prove an event or create a date."},
    ]
    return {"method": "KP sidereal Placidus cusps with Vimshottari star and sub-lords", "event": request.event, "cusps": cusps, "points": points, "significators": significators, "ruling_planets": ruling_planets, "event_timing": {"target_houses": list(target_houses), "cusp_sub_lords": event_cusps, "cusp_decision_chains": cusp_decision_chains, "candidate_significators": supporting, "ranked_significators": ranked_significators, "hierarchy_weights": hierarchy_weights, "cards": cards}, "explanatory_pack": kp_pack(request.event, list(target_houses)), "notice": "KP Studio presents calculation inputs and a declared significator hierarchy for review. It does not make guaranteed predictions or replace a full practitioner-led significator analysis."}


EXALTATION = {"Sun": 10, "Moon": 33, "Mars": 298, "Mercury": 165, "Jupiter": 95, "Venus": 357, "Saturn": 200}
NAISARGIKA_BALA = {"Sun": 60, "Moon": 51.43, "Mars": 17.14, "Mercury": 25.71, "Jupiter": 34.29, "Venus": 42.86, "Saturn": 8.57}
DIG_DIRECTIONS = {"Sun": 10, "Mars": 10, "Moon": 4, "Venus": 4, "Jupiter": 1, "Mercury": 1, "Saturn": 7}
MEAN_DAILY_MOTION = {"Sun": 0.9856, "Moon": 13.176, "Mars": 0.524, "Mercury": 1.383, "Jupiter": 0.083, "Venus": 1.2, "Saturn": 0.033}

# Classical Bhinna-Ashtakavarga bindu rules. Each tuple is the house distance
# (1-12) from the contributing body/Lagna that gives one bindu to the subject.
BAV_RULES = {
    "Sun": {"Sun": (1,2,4,7,8,9,10,11), "Moon": (3,6,10,11), "Mars": (1,2,4,7,8,9,10,11), "Mercury": (3,5,6,9,10,11), "Jupiter": (5,6,9,11), "Venus": (6,7,12), "Saturn": (1,2,4,7,8,9,10,11), "Lagna": (3,4,6,10,11)},
    "Moon": {"Sun": (3,6,7,8,10,11), "Moon": (1,3,6,7,10,11), "Mars": (2,3,5,6,9,10,11), "Mercury": (1,3,4,5,7,8,10,11), "Jupiter": (1,4,7,8,10,11), "Venus": (3,4,5,7,9,10,11), "Saturn": (3,5,6,11), "Lagna": (3,6,10,11)},
    "Mars": {"Sun": (3,5,6,10,11), "Moon": (3,6,11), "Mars": (1,2,4,7,8,10,11), "Mercury": (3,5,6,11), "Jupiter": (6,10,11,12), "Venus": (6,8,11,12), "Saturn": (1,4,7,8,9,10,11), "Lagna": (1,3,6,10,11)},
    "Mercury": {"Sun": (5,6,9,11,12), "Moon": (2,4,6,8,10,11), "Mars": (1,2,4,7,8,9,10,11), "Mercury": (1,3,5,6,9,10,11,12), "Jupiter": (6,8,11,12), "Venus": (1,2,3,4,5,8,9,11), "Saturn": (1,2,4,7,8,9,10,11), "Lagna": (1,2,4,6,8,10,11)},
    "Jupiter": {"Sun": (1,2,3,4,7,8,9,10,11), "Moon": (2,5,7,9,11), "Mars": (1,2,4,7,8,10,11), "Mercury": (1,2,4,5,6,9,10,11), "Jupiter": (1,2,3,4,7,8,10,11), "Venus": (2,5,6,9,10,11), "Saturn": (3,5,6,12), "Lagna": (1,2,4,5,6,7,9,10,11)},
    "Venus": {"Sun": (8,11,12), "Moon": (1,2,3,4,5,8,9,11,12), "Mars": (3,5,6,9,11,12), "Mercury": (3,5,6,9,11), "Jupiter": (5,8,9,10,11), "Venus": (1,2,3,4,5,8,9,10,11), "Saturn": (3,4,5,8,9,10,11), "Lagna": (1,2,3,4,5,8,9,11)},
    "Saturn": {"Sun": (1,2,4,7,8,10,11), "Moon": (3,6,11), "Mars": (3,5,6,10,11,12), "Mercury": (6,8,9,10,11,12), "Jupiter": (5,6,11,12), "Venus": (6,11,12), "Saturn": (3,5,6,11), "Lagna": (1,3,4,6,10,11)},
}

# Published classical Bhinna-Ashtakavarga table checksums.  Keeping these next
# to the rule table prevents quiet regressions when a house entry is edited.
BAV_EXPECTED_TOTALS = {"Sun": 48, "Moon": 49, "Mars": 39, "Mercury": 54, "Jupiter": 56, "Venus": 52, "Saturn": 39}
SARVASHTAKAVARGA_EXPECTED_TOTAL = 337

# Corrected entries: Sun receives bindus from Mercury and Lagna in the 12th,
# and Moon receives one from Jupiter in the 12th.
BAV_RULES["Sun"]["Mercury"] = (3, 5, 6, 9, 10, 11, 12)
BAV_RULES["Sun"]["Lagna"] = (3, 4, 6, 10, 11, 12)
BAV_RULES["Moon"]["Jupiter"] = (1, 4, 7, 8, 10, 11, 12)


def strengths(request: ChartRequest, settings: Settings) -> dict:
    """Bhinna/Sarvashtakavarga plus transparent, component-level strength factors."""
    _, jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    asc = swe.houses_ex(jd, request.latitude, request.longitude, b"W", swe.FLG_SIDEREAL)[1][0] % 360
    # FLG_SPEED is required for a meaningful Chesta-motion component.
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL | swe.FLG_SPEED
    positions = {}
    rows = []
    for name, code in PLANETS.items():
        if name == "Rahu":
            continue
        values = swe.calc_ut(jd, code, flags)[0]
        longitude, speed = values[0] % 360, values[3]
        positions[name] = longitude
        house = _whole_sign_house(longitude, asc)
        distance = min((longitude - EXALTATION[name]) % 360, (EXALTATION[name] - longitude) % 360)
        uchcha = round(max(0, 60 * (1 - distance / 180)), 2)
        desired = DIG_DIRECTIONS[name]
        direction_distance = min((house - desired) % 12, (desired - house) % 12)
        dig = round(max(0, 60 - direction_distance * 10), 2)
        kendra = 60 if house in {1, 4, 7, 10} else 30 if house in {2, 5, 8, 11} else 15
        cheshta = round(min(60, abs(speed) / MEAN_DAILY_MOTION[name] * 30), 2)
        rows.append({"planet": name, "house": house, "components": {"uchcha_bala": uchcha, "kendra_bala": kendra, "dig_bala": dig, "cheshta_motion_index": cheshta, "naisargika_bala": NAISARGIKA_BALA[name]}, "component_score": round(uchcha + kendra + dig + cheshta + NAISARGIKA_BALA[name], 2)})
    positions["Lagna"] = asc
    bav = {}
    for subject, contributor_rules in BAV_RULES.items():
        signs = []
        for target in range(12):
            bindus = sum(1 for contributor, allowed in contributor_rules.items() if ((target - int(positions[contributor] // 30)) % 12 + 1) in allowed)
            signs.append(bindus)
        bav[subject] = {"sign_bindus": signs, "total": sum(signs)}
    sarva = [sum(bav[planet]["sign_bindus"][sign] for planet in BAV_RULES) for sign in range(12)]
    actual_totals = {planet: data["total"] for planet, data in bav.items()}
    table_valid = actual_totals == BAV_EXPECTED_TOTALS and sum(sarva) == SARVASHTAKAVARGA_EXPECTED_TOTAL
    if not table_valid:
        raise RuntimeError("Bhinna-Ashtakavarga table checksum validation failed")
    houses = [{"house": number, "sign": SIGNS[(int(asc // 30) + number - 1) % 12], "bindus": sarva[(int(asc // 30) + number - 1) % 12]} for number in range(1, 13)]
    chart = kundli(KundliRequest(**request.model_dump()), settings)
    return {"shadbala_components": rows, "bhinna_ashtakavarga": bav, "sarvashtakavarga": {"sign_bindus": sarva, "total": sum(sarva), "houses_from_lagna": houses}, "vimshopaka_bala": chart["vimshopaka_bala"], "checksums": {"valid": table_valid, "bhinna_expected_totals": BAV_EXPECTED_TOTALS, "sarvashtakavarga_expected_total": SARVASHTAKAVARGA_EXPECTED_TOTAL}, "explanatory_pack": ashtakavarga_pack(houses), "notice": "Bhinna and Sarvashtakavarga bindu tables are deterministic and checksum-validated. Vimshopaka Bala separately provides a declared 16-varga dignity score. These are calculation inputs, not outcome guarantees; remaining Shadbala components and ayanamsa variants require a selectable rule pack."}


def prashna(request: PrashnaRequest, settings: Settings) -> dict:
    chart_request = ChartRequest(birth_datetime=request.question_datetime, timezone=request.timezone, latitude=request.latitude, longitude=request.longitude)
    chart = kundli(KundliRequest(**chart_request.model_dump()), settings)
    calendar = panchang(CalendarRequest(date=request.question_datetime.date(), timezone=request.timezone, latitude=request.latitude, longitude=request.longitude))
    moon = next(item for item in chart["bodies"] if item["name"] == "Moon")
    return {"question": request.question, "question_datetime": request.question_datetime.replace(tzinfo=ZoneInfo(request.timezone)).isoformat(), "lagna": chart["bodies"][0], "moon": moon, "panchang": {"tithi": calendar["tithi"], "nakshatra": calendar["nakshatra"], "rahu_kaal": calendar["rahu_kaal"]}, "houses": chart["houses"], "notice": "Prashna chart facts are generated at the supplied moment and location. A trained practitioner should apply the interpretive rules."}


def _whole_sign_house(longitude: float, ascendant: float) -> int:
    """Return the whole-sign house, independent of degrees within the lagna sign.

    Whole-sign houses begin at 0° of the ascendant's *sign*.  Subtracting the
    exact ascendant longitude would incorrectly move early degrees of the next
    sign back into the first house whenever the ascendant is late in its sign.
    """
    planet_sign = int((longitude % 360) // 30)
    ascendant_sign = int((ascendant % 360) // 30)
    return ((planet_sign - ascendant_sign) % 12) + 1


def _vimshopaka_band(total: float) -> str:
    if total >= 15:
        return "full support"
    if total >= 10:
        return "middling support"
    if total >= 5:
        return "limited support"
    return "very limited support"


def _vimshopaka_relationship(planet: str, sign_lord: str, natal_signs: dict[str, str], temporary_friend_houses: set[int]) -> dict:
    """Return the declared five-fold relationship used for a varga placement."""
    if sign_lord == planet:
        # The varga placement is in the planet's own sign.
        return {"grade": "own", "natural": "own", "temporary": "not applicable"}
    natural_value = 1 if sign_lord in VIMSHOPAKA_NATURAL_FRIENDS[planet] else -1 if sign_lord in VIMSHOPAKA_NATURAL_ENEMIES[planet] else 0
    natural = "friend" if natural_value == 1 else "enemy" if natural_value == -1 else "neutral"
    relative_house = ((SIGNS.index(natal_signs[sign_lord]) - SIGNS.index(natal_signs[planet])) % 12) + 1
    temporary_value = 1 if relative_house in temporary_friend_houses else -1
    temporary = "friend" if temporary_value == 1 else "enemy"
    grade = {2: "great_friend", 1: "friend", 0: "neutral", -1: "enemy", -2: "great_enemy"}[natural_value + temporary_value]
    return {
        "grade": grade,
        "natural": natural,
        "temporary": temporary,
        "temporary_relative_house": relative_house,
    }


def _vimshopaka_bala(divisional_charts: dict[str, list[dict]]) -> dict:
    """Calculate transparent Shodashavarga Vimshopaka Bala for seven grahas."""
    rule_pack = _vimshopaka_rule_pack()
    natal_signs = {str(item["name"]): str(item["sign"]) for item in divisional_charts["D1_rashi"] if item["name"] in VIMSHOPAKA_CLASSICAL_PLANETS}
    temporary_friend_houses = set(rule_pack["temporary_friend_houses_from_planet"])
    chart_definitions = rule_pack["charts"]
    scores = []
    for planet in VIMSHOPAKA_CLASSICAL_PLANETS:
        breakdown = []
        total = 0.0
        for chart in chart_definitions:
            chart_key, weight = str(chart["key"]), float(chart["weight"])
            placement = next(item for item in divisional_charts[chart_key] if item["name"] == planet)
            sign = str(placement["sign"])
            sign_lord = SIGN_LORDS[sign]
            relationship = (
                {"grade": "own", "natural": "own", "temporary": "not applicable"}
                if sign in VIMSHOPAKA_OWN_SIGNS[planet]
                else _vimshopaka_relationship(planet, sign_lord, natal_signs, temporary_friend_houses)
            )
            varga_viswa = int(rule_pack["varga_viswa"][relationship["grade"]])
            contribution = round(weight * varga_viswa / int(rule_pack["scale_max"]), 3)
            total += contribution
            breakdown.append({
                "chart": chart_key,
                "label": chart["label"],
                "weight": weight,
                "sign": sign,
                "sign_lord": sign_lord,
                "relationship": relationship,
                "varga_viswa": varga_viswa,
                "contribution": contribution,
            })
        total = round(total, 3)
        strongest = sorted(breakdown, key=lambda item: (-item["contribution"], item["chart"]))[:3]
        scores.append({
            "planet": planet,
            "score": total,
            "out_of": int(rule_pack["scale_max"]),
            "band": _vimshopaka_band(total),
            "strongest_contributors": [{"chart": item["chart"], "contribution": item["contribution"]} for item in strongest],
            "varga_breakdown": breakdown,
        })
    total_weight = round(sum(float(chart["weight"]) for chart in chart_definitions), 3)
    return {
        "rule_pack": {"id": rule_pack["id"], "version": rule_pack["version"], "scheme": rule_pack["scheme"]},
        "formula": rule_pack["formula"],
        "scale_max": rule_pack["scale_max"],
        "chart_weights": [{"chart": chart["key"], "label": chart["label"], "weight": chart["weight"]} for chart in chart_definitions],
        "planet_scores": scores,
        "excluded_planets": [
            {"planet": "Rahu", "reason": "This seven-graha pack does not apply a tradition-specific node dignity rule."},
            {"planet": "Ketu", "reason": "This seven-graha pack does not apply a tradition-specific node dignity rule."},
        ],
        "checksums": {"chart_count": len(chart_definitions), "weight_total": total_weight, "valid": len(chart_definitions) == 16 and total_weight == float(rule_pack["scale_max"])},
        "notice": "Vimshopaka Bala is a weighted dignity screen, not an event prediction or timing result. D40, D45 and D60 should be used only with a verified birth time and alongside house lordship, aspects, dasha and transit context.",
    }


def kundli(request: KundliRequest, settings: Settings) -> dict:
    utc, jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    asc = swe.houses_ex(jd, request.latitude, request.longitude, b"W", swe.FLG_SIDEREAL)[1][0] % 360
    planets = _positions(jd, True)
    bodies = [{"name": "Ascendant", "longitude": round(asc, 6), "sign": SIGNS[int(asc // 30)], "house": 1}]
    for planet in planets:
        bodies.append({"name": planet.name, "longitude": planet.longitude, "sign": planet.sign, "nakshatra": planet.nakshatra, "house": _whole_sign_house(planet.longitude, asc)})
    houses = [{"house": number, "sign": SIGNS[(int(asc // 30) + number - 1) % 12], "occupants": [body["name"] for body in bodies if body.get("house") == number]} for number in range(1, 13)]
    def varga(divisor: int, sign_rule) -> tuple[dict, list[dict]]:
        divisional_ascendant = _divisional_longitude(asc, divisor, sign_rule(asc))
        output = []
        for planet in planets:
            divisional_longitude = _divisional_longitude(planet.longitude, divisor, sign_rule(planet.longitude))
            output.append({"name": planet.name, "longitude": round(divisional_longitude, 6), "sign": SIGNS[int(divisional_longitude // 30)], "house": _whole_sign_house(divisional_longitude, divisional_ascendant)})
        return (
            {"longitude": round(divisional_ascendant, 6), "sign": SIGNS[int(divisional_ascendant // 30)]},
            output,
        )

    varga_rules = {
        "D2_hora": (2, _hora_sign),
        "D3_drekkana": (3, _drekkana_sign),
        "D4_chaturthamsha": (4, _chaturthamsha_sign),
        "D7_saptamsa": (7, _saptamsa_sign),
        "D9_navamsa": (9, _navamsa_sign),
        "D10_dashamsa": (10, _dashamsa_sign),
        "D12_dwadashamsha": (12, _dwadashamsha_sign),
        "D16_shodashamsha": (16, _shodashamsha_sign),
        "D20_vimshamsha": (20, _vimshamsha_sign),
        "D24_siddhamsha": (24, _siddhamsha_sign),
        "D27_bhamsa": (27, _bhamsa_sign),
        "D30_trimshamsha": (30, _trimshamsha_sign),
        "D40_khavedamsha": (40, _khavedamsha_sign),
        "D45_akshavedamsha": (45, _akshavedamsha_sign),
        "D60_shashtiamsha": (60, _shashtiamsha_sign),
    }
    divisional_ascendants: dict[str, dict] = {}
    # Keep the historical D1 key for reports and API clients, while D1_rashi
    # gives the chart a consistent descriptive identifier beside other vargas.
    divisional_charts: dict[str, list[dict]] = {"D1": bodies, "D1_rashi": bodies}
    for key, (divisor, sign_rule) in varga_rules.items():
        divisional_ascendants[key], divisional_charts[key] = varga(divisor, sign_rule)
    vimshopaka_bala = _vimshopaka_bala(divisional_charts)
    explanatory_packs = {
        key: divisional_pack(
            key,
            (divisional_ascendants.get(key) or {"sign": bodies[0]["sign"]})["sign"],
            divisional_charts[key],
            DIVISIONAL_CHART_META[key],
        )
        for key in DIVISIONAL_CHART_META
    }
    return {
        "layout": request.layout,
        "utc_iso": utc.isoformat(),
        "ayanamsa": "Lahiri",
        "houses": houses,
        "bodies": bodies,
        "divisional_ascendants": divisional_ascendants,
        "divisional_charts": divisional_charts,
        "divisional_chart_meta": DIVISIONAL_CHART_META,
        "explanatory_packs": explanatory_packs,
        "vimshopaka_bala": vimshopaka_bala,
        "notice": "D2 through D60 use explicit declared Parashari division rules with whole-sign houses. D20, D27, D40, D45 and especially D60 are detailed cross-checks, not standalone outcome guarantees; they require an accurate birth time.",
    }


def _moon_facts(request: ChartRequest, settings: Settings) -> dict:
    _, jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    moon = swe.calc_ut(jd, swe.MOON, swe.FLG_SWIEPH | swe.FLG_SIDEREAL)[0][0] % 360
    nakshatra = int(moon // NAKSHATRA_SPAN)
    nakshatra_offset = moon % NAKSHATRA_SPAN
    return {
        "longitude": moon,
        "sign": int(moon // 30),
        "sign_name": SIGNS[int(moon // 30)],
        "nakshatra": nakshatra,
        "nakshatra_name": NAKSHATRAS[nakshatra],
        "pada": min(4, int(nakshatra_offset / (NAKSHATRA_SPAN / 4)) + 1),
        "kp": _kp_sublord(moon),
    }


def _manglik(request: ChartRequest, settings: Settings) -> dict:
    _, jd = _utc_and_jd(request, settings)
    swe.set_sid_mode(swe.SIDM_LAHIRI)
    flags = swe.FLG_SWIEPH | swe.FLG_SIDEREAL
    mars = swe.calc_ut(jd, swe.MARS, flags)[0][0] % 360
    moon = swe.calc_ut(jd, swe.MOON, flags)[0][0] % 360
    asc = swe.houses_ex(jd, request.latitude, request.longitude, b"W", flags)[1][0] % 360
    sensitive = {1, 4, 7, 8, 12}
    from_asc, from_moon = _whole_sign_house(mars, asc), _whole_sign_house(mars, moon)
    return {"from_lagna_house": from_asc, "from_moon_house": from_moon, "flagged": from_asc in sensitive or from_moon in sensitive, "rule": "Mars in houses 1, 4, 7, 8 or 12 from Lagna or Moon"}


def _placement_snapshot(placement: dict) -> dict:
    """Expose a small, calculation-backed placement fact for matching evidence."""
    return {"planet": placement["name"], "sign": placement["sign"], "house": placement["house"]}


def _relationship_chart_evidence(request: ChartRequest, settings: Settings) -> dict:
    """Return individual-chart facts used only as corroborating matching evidence.

    This deliberately does not turn D9 or a Manglik screen into a compatibility
    verdict.  It keeps the raw, traceable ingredients visible for a pair review.
    """
    chart = kundli(KundliRequest(**request.model_dump()), settings)
    natal_bodies = [body for body in chart["bodies"] if body["name"] != "Ascendant"]
    ascendant_sign = str(chart["bodies"][0]["sign"])
    natal_by_name = {str(body["name"]): body for body in natal_bodies}
    seventh_house_sign = SIGNS[(SIGNS.index(ascendant_sign) + 6) % 12]
    seventh_lord = SIGN_LORDS[seventh_house_sign]
    rule_engine = evaluate_rule_engine(
        ascendant_sign,
        [{"name": body["name"], "sign": body["sign"], "longitude": body["longitude"]} for body in natal_bodies],
    )
    manglik = next(item for item in rule_engine["doshas"] if item["id"] == "manglik")
    manglik_bhanga = [
        {
            "id": item["id"],
            "status": item["status"],
            "condition": item["condition"],
            "effect": item["effect"],
        }
        for item in rule_engine["bhanga_review"]
        if item["for"] == "manglik"
    ]
    d9_bodies = {str(body["name"]): body for body in chart["divisional_charts"]["D9_navamsa"]}
    d9_ascendant = str(chart["divisional_ascendants"]["D9_navamsa"]["sign"])
    d9_seventh_sign = SIGNS[(SIGNS.index(d9_ascendant) + 6) % 12]
    d9_seventh_lord = SIGN_LORDS[d9_seventh_sign]
    return {
        "natal_relationship_facts": {
            "ascendant_sign": ascendant_sign,
            "seventh_house_sign": seventh_house_sign,
            "seventh_lord": seventh_lord,
            "seventh_lord_placement": _placement_snapshot(natal_by_name[seventh_lord]),
            "venus_placement": _placement_snapshot(natal_by_name["Venus"]),
            "jupiter_placement": _placement_snapshot(natal_by_name["Jupiter"]),
        },
        "manglik_screen": {
            "status": manglik["status"],
            "triggered_references": manglik["pattern_coverage"]["triggered_references"],
            "triggered_reference_count": manglik["pattern_coverage"]["triggered_reference_count"],
            "configured_references": manglik["pattern_coverage"]["declared_reference_count"],
            "mitigating_review": manglik_bhanga,
            "notice": "This is an individual Lagna/Moon/Venus reference screen. It is not, by itself, a compatibility verdict or an automatic dosha-bhanga decision.",
        },
        "d9_corroboration": {
            "scope": "D9 is a supporting relationship-strength cross-check. It does not independently decide compatibility or marriage outcome.",
            "ascendant_sign": d9_ascendant,
            "seventh_house_sign": d9_seventh_sign,
            "seventh_lord": d9_seventh_lord,
            "seventh_lord_placement": _placement_snapshot(d9_bodies[d9_seventh_lord]),
            "venus_placement": _placement_snapshot(d9_bodies["Venus"]),
            "jupiter_placement": _placement_snapshot(d9_bodies["Jupiter"]),
            "moon_sign": d9_bodies["Moon"]["sign"],
            "moon_sign_lord": SIGN_LORDS[d9_bodies["Moon"]["sign"]],
        },
    }


def _pair_manglik_evidence(first: dict, second: dict, first_label: str, second_label: str) -> dict:
    first_screen, second_screen = first["manglik_screen"], second["manglik_screen"]
    first_flagged = first_screen["status"] == "flagged"
    second_flagged = second_screen["status"] == "flagged"
    if first_flagged and second_flagged:
        status = "both_individual_screens_flagged_review_required"
        conclusion = "Both individual screens triggered. This does not automatically balance or cancel the condition; tradition-specific matching review is required."
    elif first_flagged or second_flagged:
        status = "one_individual_screen_flagged_review_required"
        flagged_label = first_label if first_flagged else second_label
        conclusion = f"{flagged_label}'s individual screen triggered. Pair compatibility needs a declared tradition-specific review; no automatic cancellation is applied."
    else:
        status = "not_flagged_in_declared_individual_screens"
        conclusion = "Neither individual Lagna/Moon/Venus screen triggered under the configured rule. This is not a complete compatibility conclusion."
    return {
        "status": status,
        "profiles": {
            first_label: first_screen,
            second_label: second_screen,
        },
        "conclusion": conclusion,
        "guardrail": "Individual mitigating factors are review facts only. They are never converted into automatic Manglik dosha-bhanga or match approval.",
    }


def _point_text(value: float | int) -> str:
    """Render declared table points without needless trailing decimals."""
    numeric = float(value)
    return str(int(numeric)) if numeric.is_integer() else str(numeric)


def _koota_interpretation(kuta: dict) -> dict:
    """Turn one calculated Koota into a concise, traceable Hinglish explanation.

    This is deliberately a reading of the already calculated table row.  It does
    not infer a compatibility verdict from a score or invent chart claims.
    """
    score, maximum = float(kuta["score"]), float(kuta["maximum"])
    evidence, kuta_id = kuta["evidence"], kuta["id"]
    if score == maximum:
        status = "declared_table_support"
    elif score == 0:
        status = "review_signal"
    else:
        status = "mixed_table_signal"

    if kuta_id == "varna":
        detail = (
            f"Declared direction mein groom-reference ka Varna {evidence['groom_varna']} aur bride-reference ka "
            f"{evidence['bride_varna']} hai; table score {_point_text(score)}/{_point_text(maximum)} hai. "
            "Yeh parampara ka score component hai, kisi vyakti ki value judgement nahi."
        )
    elif kuta_id == "vashya":
        detail = (
            f"Vashya classes {evidence['bride_vashya']} se {evidence['groom_vashya']} ke declared table relation par "
            f"{_point_text(score)}/{_point_text(maximum)} mila hai."
        )
    elif kuta_id == "tara":
        detail = (
            f"Tara calculation mein bride-to-groom position {evidence['bride_to_groom_tara']} aur groom-to-bride position "
            f"{evidence['groom_to_bride_tara']} aayi; declared table mein {_point_text(score)}/{_point_text(maximum)} mila hai."
        )
    elif kuta_id == "yoni":
        detail = (
            f"Yoni table mein {evidence['bride_yoni']} aur {evidence['groom_yoni']} pairing par "
            f"{_point_text(score)}/{_point_text(maximum)} mila hai. Yeh keval traditional table component hai, practical consent ya intimacy ka measure nahi."
        )
    elif kuta_id == "graha_maitri":
        detail = (
            f"Moon-sign lords {evidence['bride_moon_sign_lord']} aur {evidence['groom_moon_sign_lord']} ke declared friendship relation par "
            f"{_point_text(score)}/{_point_text(maximum)} mila hai ({evidence['bride_to_groom_relation']} / {evidence['groom_to_bride_relation']})."
        )
    elif kuta_id == "gana":
        detail = (
            f"Gana classes {evidence['bride_gana']} aur {evidence['groom_gana']} ke declared table relation par "
            f"{_point_text(score)}/{_point_text(maximum)} mila hai."
        )
    elif kuta_id == "bhakoot":
        if score == 0:
            detail = (
                f"Moon-sign distance {evidence['moon_sign_distance']} hai, jo declared {evidence['dosha_pattern']} pattern mein aati hai; "
                f"isliye {_point_text(score)}/{_point_text(maximum)} aur practitioner review signal dikhaya gaya hai."
            )
        else:
            detail = (
                f"Moon-sign distance {evidence['moon_sign_distance']} declared 2/12, 5/9 ya 6/8 pattern mein nahi aati; "
                f"table score {_point_text(score)}/{_point_text(maximum)} hai."
            )
    elif kuta_id == "nadi":
        if evidence["same_nadi"]:
            detail = (
                f"Dono Moon-nakshatra ka declared Nadi group {evidence['groom_nadi']} hai; isliye {_point_text(score)}/{_point_text(maximum)} aur "
                "tradition-specific review signal dikhaya gaya hai."
            )
        else:
            detail = (
                f"Declared Nadi groups {evidence['bride_nadi']} aur {evidence['groom_nadi']} alag hain; table score "
                f"{_point_text(score)}/{_point_text(maximum)} hai."
            )
    else:
        detail = f"Declared table score {_point_text(score)}/{_point_text(maximum)} hai."

    return {
        "id": kuta_id,
        "name": kuta["name"],
        "score": score,
        "maximum": maximum,
        "status": status,
        "detail": detail,
    }


def _match_interpretation(
    kutas: list[dict],
    total: float,
    maximum: float,
    pair_manglik: dict,
    nadi_review: dict,
    bhakoot_review: dict,
    exception_candidates: list[dict],
    relationship_a: dict,
    relationship_b: dict,
    first_label: str,
    second_label: str,
) -> dict:
    """Create a user-facing explanation from declared evidence only."""
    koota_notes = [_koota_interpretation(kuta) for kuta in kutas]
    full_score_names = [note["name"] for note in koota_notes if note["status"] == "declared_table_support"]
    review_names = [note["name"] for note in koota_notes if note["status"] == "review_signal"]
    review_reasons = []
    if bhakoot_review["status"] == "review_required":
        review_reasons.append({"title": "Bhakoot review", "detail": _koota_interpretation(next(kuta for kuta in kutas if kuta["id"] == "bhakoot"))["detail"]})
    if nadi_review["status"] == "review_required":
        review_reasons.append({"title": "Nadi review", "detail": _koota_interpretation(next(kuta for kuta in kutas if kuta["id"] == "nadi"))["detail"]})
    if pair_manglik["status"] != "not_flagged_in_declared_individual_screens":
        review_reasons.append({"title": "Manglik pair review", "detail": pair_manglik["conclusion"]})
    for candidate in exception_candidates:
        review_reasons.append({
            "title": f"{candidate['for'].title()} exception candidate",
            "detail": f"{candidate['condition']} {candidate['effect']}",
        })

    d9_facts = []
    for label, relationship in ((first_label, relationship_a), (second_label, relationship_b)):
        d9 = relationship["d9_corroboration"]
        placement = d9["seventh_lord_placement"]
        d9_facts.append({
            "profile": label,
            "detail": (
                f"D9 mein seventh lord {d9['seventh_lord']} {placement['sign']} ke house {placement['house']} mein hai; "
                "ise sirf relationship-strength cross-check ke roop mein dekha gaya hai."
            ),
        })

    positive_text = ", ".join(full_score_names) if full_score_names else "koi bhi full-score component nahi"
    review_text = ", ".join(review_names) if review_names else "koi declared zero-score review signal nahi"
    if review_reasons:
        headline = "Evidence review required"
        summary = (
            f"Dekhiye, declared Ashtakoota table mein {_point_text(total)}/{_point_text(maximum)} aaye hain. "
            f"Full-score signals: {positive_text}. Review signals: {review_text}. "
            "Isliye ise final haan/naa nahi, balki focused practitioner review ke saath dekhna chahiye."
        )
    else:
        headline = "Declared table evidence available"
        summary = (
            f"Dekhiye, declared Ashtakoota table mein {_point_text(total)}/{_point_text(maximum)} aaye hain. "
            f"Full-score signals: {positive_text}. {review_text.capitalize()}. "
            "Yeh supportive table evidence hai, lekin final decision communication, consent, values aur practical compatibility ke saath hi lena chahiye."
        )

    return {
        "version": "match-interpretation-v1",
        "headline": headline,
        "summary": summary,
        "kootas": koota_notes,
        "review_reasons": review_reasons,
        "d9_facts": d9_facts,
        "guardrail": "This explanation only translates declared scores and evidence. It does not approve, reject, guarantee, or override either person's consent and practical judgement.",
    }


def matchmaking(request: MatchmakingRequest, settings: Settings) -> dict:
    first, second = _moon_facts(request.person_a, settings), _moon_facts(request.person_b, settings)
    legacy_manglik_a, legacy_manglik_b = _manglik(request.person_a, settings), _manglik(request.person_b, settings)
    relationship_a = _relationship_chart_evidence(request.person_a, settings)
    relationship_b = _relationship_chart_evidence(request.person_b, settings)
    if request.classical_scoring_order == "person_b_as_groom":
        groom, bride = second, first
        groom_label, bride_label = request.person_b_label, request.person_a_label
        groom_relationship, bride_relationship = relationship_b, relationship_a
    else:
        groom, bride = first, second
        groom_label, bride_label = request.person_a_label, request.person_b_label
        groom_relationship, bride_relationship = relationship_a, relationship_b
    classical_ashtakoota = evaluate_classical_ashtakoota(
        groom,
        bride,
        groom_d9_moon_lord=groom_relationship["d9_corroboration"]["moon_sign_lord"],
        bride_d9_moon_lord=bride_relationship["d9_corroboration"]["moon_sign_lord"],
    )
    kutas = classical_ashtakoota["kutas"]
    kuta_by_id = {item["id"]: item for item in kutas}
    total = classical_ashtakoota["score"]
    nadi_score = kuta_by_id["nadi"]["score"]
    bhakoot_score = kuta_by_id["bhakoot"]["score"]
    sign_distance = kuta_by_id["bhakoot"]["evidence"]["moon_sign_distance"]
    manglik_a = {
        **legacy_manglik_a,
        "legacy_lagna_moon_flagged": legacy_manglik_a["flagged"],
        "flagged": relationship_a["manglik_screen"]["status"] == "flagged",
        "rule": "Mars in configured houses from Lagna, Moon or Venus",
        "multi_reference_screen": relationship_a["manglik_screen"],
    }
    manglik_b = {
        **legacy_manglik_b,
        "legacy_lagna_moon_flagged": legacy_manglik_b["flagged"],
        "flagged": relationship_b["manglik_screen"]["status"] == "flagged",
        "rule": "Mars in configured houses from Lagna, Moon or Venus",
        "multi_reference_screen": relationship_b["manglik_screen"],
    }
    _, jd_a = _utc_and_jd(request.person_a, settings); _, jd_b = _utc_and_jd(request.person_b, settings)
    western_a, western_b = _positions(jd_a, False), _positions(jd_b, False)
    cross_aspects = []
    for left in western_a:
        for right in western_b:
            cross_aspects.extend([{**item, "person_a": item.pop("first"), "person_b": item.pop("second")} for item in _aspects([left, right])])
    kp_score = 100 if first["kp"]["sub_lord"] == second["kp"]["sub_lord"] else 70 if first["kp"]["star_lord"] == second["kp"]["star_lord"] else 45
    nadi_exceptions = [item for item in classical_ashtakoota["exception_candidates"] if item["for"] == "nadi"]
    bhakoot_exceptions = [item for item in classical_ashtakoota["exception_candidates"] if item["for"] == "bhakoot"]
    gana_exceptions = [item for item in classical_ashtakoota["exception_candidates"] if item["for"] == "gana"]
    nadi_review = {
        "status": "review_required" if nadi_score == 0 else "not_flagged_in_declared_table",
        "same_nadi_group": kuta_by_id["nadi"]["evidence"]["same_nadi"],
        "score": nadi_score,
        "maximum": 8,
        "groom_nadi": kuta_by_id["nadi"]["evidence"]["groom_nadi"],
        "bride_nadi": kuta_by_id["nadi"]["evidence"]["bride_nadi"],
        "exception_candidates": nadi_exceptions,
        "notice": "This declared table uses the Moon-nakshatra Nadi groups. Listed exception candidates never auto-change the score.",
    }
    bhakoot_review = {
        "status": "review_required" if bhakoot_score == 0 else "not_flagged_in_declared_table",
        "moon_sign_distance": sign_distance,
        "score": bhakoot_score,
        "maximum": 7,
        "dosha_pattern": kuta_by_id["bhakoot"]["evidence"]["dosha_pattern"],
        "exception_candidates": bhakoot_exceptions,
        "notice": "This declared table checks 2/12, 5/9 and 6/8 Moon-sign relations only. Listed exception candidates never auto-change the score.",
    }
    pair_manglik = _pair_manglik_evidence(relationship_a, relationship_b, request.person_a_label, request.person_b_label)
    review_factors = []
    if nadi_review["status"] == "review_required":
        review_factors.append("Nadi baseline requires tradition-specific review.")
    if bhakoot_review["status"] == "review_required":
        review_factors.append("Bhakoot baseline requires tradition-specific review.")
    if pair_manglik["status"] != "not_flagged_in_declared_individual_screens":
        review_factors.append("At least one individual Manglik screen requires pair-level review.")
    for candidate in [*nadi_exceptions, *bhakoot_exceptions, *gana_exceptions]:
        review_factors.append(f"{candidate['for'].title()} has a declared exception candidate that still needs tradition-specific review.")
    summary_status = "review_required" if review_factors else "baseline_evidence_available"
    interpretation = _match_interpretation(
        kutas,
        total,
        classical_ashtakoota["maximum"],
        pair_manglik,
        nadi_review,
        bhakoot_review,
        classical_ashtakoota["exception_candidates"],
        relationship_a,
        relationship_b,
        request.person_a_label,
        request.person_b_label,
    )
    marriage_matching_evidence = {
        "version": "marriage-matching-evidence-v3",
        "scope": "Traceable evidence for a two-chart marriage comparison; it is not consent advice, a guarantee, or a replacement for both people's practical judgement.",
        "classical_scoring_order": {"request_value": request.classical_scoring_order, "groom_reference": groom_label, "bride_reference": bride_label, "notice": "Traditional direction-dependent tables use this declared calculation order only; it is not an identity or suitability judgement."},
        "pair_manglik": pair_manglik,
        "ashtakoota_review": {
            "score": total,
            "maximum": classical_ashtakoota["maximum"],
            "rule_pack": classical_ashtakoota["rule_pack"],
            "exception_candidates": classical_ashtakoota["exception_candidates"],
            "gana_exception_candidates": gana_exceptions,
            "nadi": nadi_review,
            "bhakoot": bhakoot_review,
            "notice": "Each Koota uses the declared table pack and calculation order. No pass/fail or automatic acceptance threshold is encoded.",
        },
        "natal_relationship_facts": {
            request.person_a_label: relationship_a["natal_relationship_facts"],
            request.person_b_label: relationship_b["natal_relationship_facts"],
        },
        "d9_corroboration": {
            request.person_a_label: relationship_a["d9_corroboration"],
            request.person_b_label: relationship_b["d9_corroboration"],
        },
        "interpretation": interpretation,
        "summary": {
            "status": summary_status,
            "review_factors": review_factors,
            "conclusion": "Use this evidence alongside communication, consent, values, health, family expectations and an experienced practitioner where tradition-specific rules matter.",
        },
    }
    return {"people": [request.person_a_label, request.person_b_label], "ashtakoota": {"score": total, "maximum": classical_ashtakoota["maximum"], "kutas": kutas, "rule_pack": classical_ashtakoota["rule_pack"], "inputs": classical_ashtakoota["inputs"], "exception_candidates": classical_ashtakoota["exception_candidates"]}, "manglik": {request.person_a_label: manglik_a, request.person_b_label: manglik_b, "balance_note": pair_manglik["conclusion"]}, "marriage_matching_evidence": marriage_matching_evidence, "kp_comparison": {"score": kp_score, "moon_a": first["kp"], "moon_b": second["kp"], "notice": "Transparent Moon star/sub-lord comparison heuristic; not a complete KP compatibility judgement."}, "synastry": {"zodiac": "Tropical", "major_cross_aspects": cross_aspects}, "notice": "Ashtakoota components use a declared classical table pack and remain one part of full matching. Consult an experienced practitioner for tradition-specific review and final matching."}


def muhurat(request: MuhuratRequest) -> dict:
    """Find local Panchang planning windows for a declared event and date range.

    This remains deliberately transparent: it is a baseline finder, not an
    outcome guarantee or a substitute for regional/tradition-specific rules.
    """
    end = request.end_date or request.date
    results = []
    days_with_windows: dict[str, int] = {}
    rejected_windows = {"weekday": 0, "tithi": 0, "nakshatra": 0}
    day = request.date
    while day <= end:
        cal_request = CalendarRequest(date=day, timezone=request.timezone, latitude=request.latitude, longitude=request.longitude)
        calendar = panchang(cal_request)
        rahu = calendar["rahu_kaal"]
        for window in calendar["choghadiya"]["day"]:
            if window["name"] not in EVENT_FAVOURABLE[request.event]:
                continue
            if not (window["end"] <= rahu["start"] or window["start"] >= rahu["end"]):
                continue
            start_at = datetime.fromisoformat(window["start"])
            end_at = datetime.fromisoformat(window["end"])
            accepted, _, rejected, _ = _event_window_screen(request.event, start_at, end_at)
            if not accepted:
                for reason in rejected:
                    rejected_windows[reason] += 1
                continue
            screened = _event_specific_window(request.event, window, rahu, calendar)
            if screened is not None:
                results.append(screened)
                days_with_windows[day.isoformat()] = days_with_windows.get(day.isoformat(), 0) + 1
        day += timedelta(days=1)
    return {
        "event": request.event,
        "event_label": MUHURAT_EVENT_LABELS[request.event],
        "timezone": request.timezone,
        "date_range": {"start": request.date.isoformat(), "end": end.isoformat(), "days": (end - request.date).days + 1},
        "location": {"timezone": request.timezone, "latitude": request.latitude, "longitude": request.longitude},
        "windows": results,
        "daily_summary": [
            {"date": day, "window_count": count}
            for day, count in sorted(days_with_windows.items())
        ],
        "rules_applied": {
            "event_favourable_choghadiya": sorted(EVENT_FAVOURABLE[request.event]),
            "excluded": ["Rahu Kaal"],
            "event_specific_screen": {
                "weekday_numbers": sorted(MUHURAT_EVENT_RULES[request.event]["weekdays"]),
                "tithi_days": sorted(MUHURAT_EVENT_RULES[request.event]["tithis"]),
                "nakshatras": sorted(MUHURAT_EVENT_RULES[request.event]["nakshatras"]),
                "check": "The full Choghadiya interval must remain within the event's declared tithi and Nakshatra screen.",
                "rejected_window_counts": rejected_windows,
            },
            "calculation": "Local sunrise and sunset from Swiss Ephemeris; Lahiri sidereal Panchang positions.",
        },
        "explanatory_pack": muhurat_pack(request.event),
        "notice": "This finder applies a declared event-specific Panchang screen, not a complete traditional Muhurat judgement. It is not a guarantee of success, safety, approval, or an outcome. Confirm the venue, local timezone, family or regional tradition, consent, contracts, and practical deadlines separately.",
    }
