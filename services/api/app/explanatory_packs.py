"""Original editorial explanations for deterministic advanced calculations.

These packs explain *how to review* facts returned by the calculation engine.
They never turn a placement, score, or favourable window into a promised life
outcome.  Keeping this content separate from ``advanced.py`` makes its source
status and safety boundary clear to the API, chat layer, and web UI.
"""

from __future__ import annotations

from typing import Any


PACK_SOURCE = {
    "type": "original_editorial",
    "title": "VEDA Astro advanced-study explanatory pack",
    "version": "veda-advanced-explanations-v1",
    "license_status": "original",
    "scope": "Explanatory guidance for calculated facts; not a copied translation or prediction source.",
}


DIVISIONAL_GUIDANCE: dict[str, dict[str, str]] = {
    "D1_rashi": {
        "label_hi": "D1 राशि", "purpose": "The main natal chart used to establish the overall chart context before any specialised chart.",
        "purpose_hi": "मुख्य जन्म-कुंडली; किसी भी विशेष वर्ग-कुंडली से पहले पूरा संदर्भ यहीं से देखा जाता है.",
        "questions": "overall chart structure, houses, lords and baseline context", "caution": "Use it with birth details that have been checked for date, time, place and timezone.",
    },
    "D2_hora": {
        "label_hi": "D2 होरा", "purpose": "A wealth-and-resources cross-check, read after D1 rather than as a standalone money promise.",
        "purpose_hi": "धन और संसाधनों का cross-check; इसे D1 के बाद देखें, अकेले धन की गारंटी के रूप में नहीं.",
        "questions": "financial resources and stewardship", "caution": "It does not determine income, investment returns, debt, or financial advice.",
    },
    "D3_drekkana": {
        "label_hi": "D3 द्रेक्काण", "purpose": "A cross-check for siblings, initiative and practical courage themes.",
        "purpose_hi": "सहोदर, पहल और व्यावहारिक साहस के विषयों का cross-check.",
        "questions": "siblings, initiative and resilience", "caution": "Read with D1 houses and real family circumstances; do not infer a relationship outcome from D3 alone.",
    },
    "D4_chaturthamsha": {
        "label_hi": "D4 चतुर्थांश", "purpose": "A property, home and fortune-oriented cross-check.",
        "purpose_hi": "घर, संपत्ति और भाग्य से जुड़े संकेतों का cross-check.",
        "questions": "home, property and settled comforts", "caution": "It is not a purchase recommendation or a guarantee about inheritance/property.",
    },
    "D7_saptamsa": {
        "label_hi": "D7 सप्तमांश", "purpose": "A children and nurturing-responsibility cross-check.",
        "purpose_hi": "संतान और पोषण/जिम्मेदारी के विषयों का cross-check.",
        "questions": "children, care and family-growth themes", "caution": "Never use it to promise, diagnose, or rule out fertility, pregnancy, or a child-related outcome.",
    },
    "D9_navamsa": {
        "label_hi": "D9 नवांश", "purpose": "A relationship, dharma and planetary-strength cross-check used alongside D1.",
        "purpose_hi": "विवाह, धर्म और ग्रह-बल का cross-check; इसे D1 के साथ देखा जाता है.",
        "questions": "relationship context, dharma and planetary support", "caution": "It does not decide compatibility, marriage, divorce, or timing by itself.",
    },
    "D10_dashamsa": {
        "label_hi": "D10 दशांश", "purpose": "A profession and contribution cross-check used alongside D1 and dasha/transit context.",
        "purpose_hi": "करियर और कार्य-योगदान का cross-check; D1, दशा और गोचर के साथ देखें.",
        "questions": "career direction, work roles and professional context", "caution": "It is not a job, promotion, salary, or business-success guarantee.",
    },
    "D12_dwadashamsha": {
        "label_hi": "D12 द्वादशांश", "purpose": "A parents and ancestry-oriented cross-check.",
        "purpose_hi": "माता-पिता और वंश-परंपरा के विषयों का cross-check.",
        "questions": "parents, lineage and inherited context", "caution": "Keep real relationships and consent central; do not use it to label family members.",
    },
    "D16_shodashamsha": {
        "label_hi": "D16 षोडशांश", "purpose": "A comforts, vehicles and lifestyle-resources cross-check.",
        "purpose_hi": "सुविधा, वाहन और जीवन-शैली के संसाधनों का cross-check.",
        "questions": "comforts, mobility and lifestyle resources", "caution": "A checked birth time is important; this is not a purchase or safety recommendation.",
    },
    "D20_vimshamsha": {
        "label_hi": "D20 विंशांश", "purpose": "A detailed spirituality and practice cross-check.",
        "purpose_hi": "आध्यात्मिकता और साधना से जुड़े विषयों का विस्तृत cross-check.",
        "questions": "spiritual interests and practice context", "caution": "Use only as a detailed cross-check with an accurately verified birth time and the person’s own beliefs.",
    },
    "D24_siddhamsha": {
        "label_hi": "D24 सिद्धांश", "purpose": "An education, learning and knowledge-oriented cross-check.",
        "purpose_hi": "शिक्षा, सीखने और ज्ञान से जुड़े विषयों का cross-check.",
        "questions": "learning, study and knowledge development", "caution": "It does not predict exam results, admissions, credentials, or intelligence.",
    },
    "D27_bhamsa": {
        "label_hi": "D27 भांश", "purpose": "A detailed strengths-and-challenges cross-check.",
        "purpose_hi": "शक्ति और चुनौतियों का विस्तृत cross-check.",
        "questions": "resilience, strengths and pressure points", "caution": "Use only with a verified birth time; do not convert it into a fixed personality verdict.",
    },
    "D30_trimshamsha": {
        "label_hi": "D30 त्रिंशांश", "purpose": "An adversity and response-pattern cross-check.",
        "purpose_hi": "कठिनाइयों और प्रतिक्रिया के पैटर्न का cross-check.",
        "questions": "adversity, stress and response patterns", "caution": "Do not use it for fear-based claims, disaster predictions, or medical/legal conclusions.",
    },
    "D40_khavedamsha": {
        "label_hi": "D40 खवेदांश", "purpose": "A detailed inherited-influences cross-check.",
        "purpose_hi": "वंशानुगत प्रभावों का विस्तृत cross-check.",
        "questions": "inherited influences and longer-term context", "caution": "It is very birth-time-sensitive and should be an expert cross-check, never a standalone conclusion.",
    },
    "D45_akshavedamsha": {
        "label_hi": "D45 अक्षवेदांश", "purpose": "A detailed character and inherited-pattern cross-check.",
        "purpose_hi": "चरित्र और वंशानुगत पैटर्न का विस्तृत cross-check.",
        "questions": "character development and inherited patterns", "caution": "It is very birth-time-sensitive; avoid fixed labels about character or family.",
    },
    "D60_shashtiamsha": {
        "label_hi": "D60 षष्ट्यांश", "purpose": "An expert-level subtle-context cross-check, not a standalone karmic verdict.",
        "purpose_hi": "सूक्ष्म संदर्भ का expert-level cross-check; इसे अकेले कर्म का अंतिम निर्णय न मानें.",
        "questions": "subtle context and advanced corroboration", "caution": "Extremely birth-time-sensitive. Use only after rigorous birth-time verification and never for fatalistic claims.",
    },
}


def divisional_pack(key: str, ascendant_sign: str, bodies: list[dict[str, Any]], meta: dict[str, Any]) -> dict[str, Any]:
    """Attach original, bilingual review guidance to one calculated D-chart."""
    guide = DIVISIONAL_GUIDANCE[key]
    occupied_houses = sorted({int(body["house"]) for body in bodies if body.get("name") != "Ascendant"})
    return {
        "chart": key,
        "label": f"{key.split('_')[0]} {meta['label']}",
        "label_hi": guide["label_hi"],
        "purpose": guide["purpose"],
        "purpose_hi": guide["purpose_hi"],
        "best_for": guide["questions"],
        "review_order": ["Confirm the D1 context and relevant house/lord facts.", "Review this calculated D-chart as corroboration.", "Check dasha/transit or another declared method only when relevant."],
        "birth_time_sensitivity": meta["birth_time_sensitivity"],
        "caution": guide["caution"],
        "calculated_facts": {"ascendant_sign": ascendant_sign, "occupied_houses": occupied_houses},
        "source": PACK_SOURCE,
    }


def jaimini_pack() -> dict[str, Any]:
    return {
        "title": "Jaimini review pack",
        "title_hi": "जैमिनी समीक्षा पैक",
        "reading_order": [
            "Read the selected Chara Karaka rule before attaching a life topic to a planet.",
            "Use Karakamsha, Arudha and Rashi Drishti as separate factual lenses.",
            "Treat the displayed Chara Dasha sequence as a declared baseline, not event proof.",
        ],
        "limitations": "Jaimini lineages differ on karaka count, Rahu handling and dasha procedures. This screen declares a seven-karaka system with Rahu excluded.",
        "source": PACK_SOURCE,
    }


def kp_pack(event: str, target_houses: list[int]) -> dict[str, Any]:
    return {
        "title": "KP evidence review pack",
        "title_hi": "KP साक्ष्य समीक्षा पैक",
        "reading_order": [
            f"Start with the declared {event.replace('_', ' ')} house set: {', '.join(str(house) for house in target_houses)}.",
            "Review each cusp decision chain as sub-lord, then star-lord, then sign-lord.",
            "Use ranked significators only to order further review; they do not make an event happen or create a date.",
        ],
        "limitations": "KP schools can differ in significator hierarchy and event-house selection. This screen exposes its configured baseline instead of hiding variants.",
        "source": PACK_SOURCE,
    }


def ashtakavarga_pack(houses: list[dict[str, Any]]) -> dict[str, Any]:
    ordered = sorted(houses, key=lambda item: (-int(item["bindus"]), int(item["house"])))
    return {
        "title": "Ashtakavarga review pack",
        "title_hi": "अष्टकवर्ग समीक्षा पैक",
        "reading_order": [
            "Check that the displayed Bhinna and Sarvashtakavarga checksums are valid.",
            "Compare the complete 12-house distribution rather than treating one bindu count as a verdict.",
            "Use transit, natal house/lord context and the selected rule pack before forming a practical reading.",
        ],
        "highest_bindu_houses": [{"house": item["house"], "sign": item["sign"], "bindus": item["bindus"]} for item in ordered[:3]],
        "lowest_bindu_houses": [{"house": item["house"], "sign": item["sign"], "bindus": item["bindus"]} for item in ordered[-3:]],
        "limitations": "Bindus are calculation inputs, not a promise of gain or a warning of loss. Shadbala variants and regional traditions require separately selected rule packs.",
        "source": PACK_SOURCE,
    }


def muhurat_pack(event: str) -> dict[str, Any]:
    return {
        "title": "Muhurat planning pack",
        "title_hi": "मुहूर्त योजना पैक",
        "included": ["event-favourable Choghadiya", "windows outside Rahu Kaal", "event-specific weekday, tithi and Nakshatra screen"],
        "not_included": ["regional Panchang differences", "family or lineage rules", "tara-bala", "lagna shuddhi", "personal practitioner judgement"],
        "reading_order": [
            f"Use the listed windows as a baseline for {event.replace('_', ' ')} planning.",
            "Confirm local venue, timezone, date, and family or regional rule set before relying on a window.",
            "Apply family, regional and professional requirements separately where they matter.",
        ],
        "limitations": "A listed window is not a guarantee of success, safety, acceptance, or a final traditional Muhurat judgement.",
        "source": PACK_SOURCE,
    }
