"""Original, reviewed starter corpus for the private VEDA Astro RAG collection.

These are editorial summaries, not copied passages from a classical text or a
website.  They establish a cautious common vocabulary while licensed source
material is reviewed and added through the protected knowledge endpoint.
"""

from typing import Any


STARTER_KNOWLEDGE_VERSION = "veda-editorial-baseline-2026-11"
_SOURCE = "VEDA Astro editorial baseline"


def _record(key: str, section: str, topic: str, text: str) -> dict[str, Any]:
    return {
        "key": key,
        "source": _SOURCE,
        "section": section,
        "topic": topic,
        "language": "bilingual",
        "text": text,
    }


APPROVED_STARTER_KNOWLEDGE: list[dict[str, Any]] = [
    _record(
        "scope-and-safety",
        "How to use a chart reading",
        "safety",
        """A birth chart is an interpretive framework, not a guarantee of events or a substitute for professional medical, legal, financial, or mental-health advice. A considerate reading separates calculated placements from traditional interpretation, uses possibility language, and encourages practical informed choices.\n\nजन्म कुंडली पारंपरिक व्याख्या का एक ढाँचा है; इसे निश्चित भविष्यवाणी या चिकित्सा, कानूनी, वित्तीय अथवा मानसिक स्वास्थ्य की सलाह का विकल्प नहीं मानना चाहिए। अच्छे उत्तर में गणना से प्राप्त तथ्य और पारंपरिक अर्थ अलग रखे जाते हैं, तथा निर्णय के लिए व्यावहारिक और सोच-समझकर कदम उठाने की सलाह दी जाती है।""",
    ),
    _record(
        "lagna-and-houses",
        "Lagna and the twelve houses",
        "lagna houses",
        """In a whole-sign Vedic chart, the rising sign at the recorded birth time is called the lagna. It provides the first-house reference, and the remaining houses are counted sign by sign from it. Houses describe areas of life; they do not independently prove a result. Traditional interpretation considers the house, its sign, its ruler, planets placed there, relevant aspects, and timing together.\n\nवैदिक कुंडली में जन्म समय पर उभरती राशि को लग्न कहा जाता है। लग्न से पहला भाव तय होता है और शेष भाव राशियों के क्रम से गिने जाते हैं। भाव जीवन के क्षेत्रों का संकेत देते हैं, पर अकेले किसी परिणाम को सिद्ध नहीं करते। पारंपरिक विवेचन में भाव, उसकी राशि, भावेश, वहाँ स्थित ग्रह, दृष्टि और समय—सभी को साथ देखा जाता है।""",
    ),
    _record(
        "planetary-context",
        "Planets in context",
        "planets",
        """Traditional Vedic astrology reads the Sun, Moon, Mars, Mercury, Jupiter, Venus, Saturn, Rahu, and Ketu in relationship with the full chart. A single planet in one sign is not a complete judgement. Its house, sign dignity, rulership, conjunctions, aspects, divisional context, and running period can change how a practitioner weighs a theme.\n\nपारंपरिक वैदिक ज्योतिष में सूर्य, चंद्र, मंगल, बुध, गुरु, शुक्र, शनि, राहु और केतु को पूरी कुंडली के संदर्भ में देखा जाता है। केवल किसी एक ग्रह का किसी राशि में होना पूर्ण निर्णय नहीं है। उसका भाव, राशि बल, स्वामित्व, युति, दृष्टि, वर्ग कुंडली और चल रही दशा मिलकर किसी विषय का आकलन बनाते हैं।""",
    ),
    _record(
        "moon-and-mind",
        "Moon and emotional well-being",
        "moon wellbeing",
        """The Moon is traditionally associated with feeling, habits, receptivity, and day-to-day mental rhythms. A chart discussion about the Moon should remain supportive and practical: regular rest, trusted conversation, mindful routines, and qualified care when distress persists are more important than making health claims from astrology.\n\nचंद्र को परंपरागत रूप से भावनाओं, आदतों, ग्रहणशीलता और मन की दैनिक लय से जोड़ा जाता है। चंद्र के आधार पर उत्तर सहायक और व्यावहारिक होना चाहिए—नियमित विश्राम, भरोसेमंद संवाद, सजग दिनचर्या और लंबे समय तक परेशानी रहने पर योग्य विशेषज्ञ की सहायता को महत्व दें; ज्योतिष के आधार पर स्वास्थ्य का दावा न करें।""",
    ),
    _record(
        "relationships",
        "Relationships and communication",
        "relationships family marriage",
        """For relationship questions, traditional reading may consider the first, second, fourth, fifth, seventh, and eleventh houses along with Venus, Jupiter, the Moon, and relevant timing. This is a reflective lens, not proof about another person's intentions. Helpful guidance focuses on respectful communication, consent, patience, boundaries, and shared practical planning.\n\nरिश्तों के प्रश्नों में परंपरागत रूप से पहला, दूसरा, चौथा, पाँचवाँ, सातवाँ और ग्यारहवाँ भाव, साथ में शुक्र, गुरु, चंद्र और संबंधित समय देखा जा सकता है। यह दूसरे व्यक्ति की मंशा का प्रमाण नहीं है। उपयोगी मार्गदर्शन सम्मानजनक संवाद, सहमति, धैर्य, सीमाओं और साझा व्यावहारिक योजना पर केंद्रित होना चाहिए।""",
    ),
    _record(
        "career-and-work",
        "Career and work decisions",
        "career work",
        """Career interpretation is traditionally considered through the tenth house and its ruler, with support from the second, sixth, and eleventh houses and the wider chart. It should not promise a job, promotion, income, or business result. A good response connects any symbolic theme to controllable actions such as skill-building, documentation, networking, applications, budgeting, and seeking professional advice for high-stakes decisions.\n\nकरियर के विवेचन में परंपरागत रूप से दशम भाव और उसके स्वामी को, दूसरे, छठे और ग्यारहवें भाव के सहयोग के साथ देखा जाता है। इससे नौकरी, पदोन्नति, आय या व्यवसाय का निश्चित वादा नहीं किया जा सकता। अच्छा उत्तर कौशल-विकास, काम का दस्तावेज़ीकरण, संपर्क, आवेदन, बजट और महत्वपूर्ण निर्णयों पर योग्य सलाह जैसे अपने नियंत्रण वाले कदमों से जोड़ता है।""",
    ),
    _record(
        "wealth-and-decisions",
        "Money and decision-making",
        "wealth money finance",
        """Second and eleventh houses are often discussed in relation to resources, while the entire chart and real circumstances matter. Astrology should never replace budgeting, contracts, due diligence, regulated financial advice, or risk assessment. Avoid recommendations to gamble, borrow, invest, or transact because of a chart indication alone.\n\nदूसरे और ग्यारहवें भाव को अक्सर संसाधनों से जोड़ा जाता है, लेकिन पूरी कुंडली और वास्तविक परिस्थितियाँ भी महत्वपूर्ण हैं। ज्योतिष बजट, अनुबंध, जाँच-पड़ताल, विनियमित वित्तीय सलाह या जोखिम आकलन का विकल्प नहीं है। केवल कुंडली के संकेत के आधार पर जुआ, उधार, निवेश या लेन-देन की सलाह नहीं देनी चाहिए।""",
    ),
    _record(
        "vimshottari-dasha",
        "Vimshottari dasha",
        "dasha timing",
        """Vimshottari dasha is a traditional timing framework that sequences planetary periods from the Moon's birth nakshatra. A dasha is interpreted with the natal chart; it is not an event calendar by itself. Start and end dates are calculation facts, while their meaning is a cautious traditional interpretation that may be strengthened or moderated by other chart factors.\n\nविंशोत्तरी दशा चंद्र के जन्म नक्षत्र से ग्रह-अवधियों का क्रम बताने वाली पारंपरिक समय-पद्धति है। दशा को जन्म कुंडली के साथ पढ़ा जाता है; यह अपने आप में घटनाओं की निश्चित तिथि-सूची नहीं है। आरंभ और समाप्ति की तिथियाँ गणना के तथ्य हैं, जबकि उनका अर्थ अन्य कुंडली कारकों से मजबूत या नरम होने वाली सावधानीपूर्ण पारंपरिक व्याख्या है।""",
    ),
    _record(
        "gochar",
        "Gochar and transits",
        "gochar transits",
        """Gochar describes current planetary positions in relation to a natal chart. It is useful for identifying themes that a tradition may consider active, but it should be read with natal placements, dasha, and real context. Do not treat a transit as a certainty, deadline, or reason to avoid necessary care or responsibility.\n\nगोचर जन्म कुंडली के संबंध में वर्तमान ग्रह-स्थितियों का वर्णन करता है। इससे परंपरा में सक्रिय माने जाने वाले विषयों का संकेत मिल सकता है, पर इसे जन्म स्थिति, दशा और वास्तविक परिस्थिति के साथ पढ़ना चाहिए। गोचर को निश्चित घटना, अंतिम समय-सीमा या आवश्यक जिम्मेदारी से बचने का कारण नहीं मानना चाहिए।""",
    ),
    _record(
        "nakshatra",
        "Nakshatra context",
        "nakshatra",
        """Nakshatras divide the sidereal zodiac into twenty-seven lunar sections in a common Vedic framework. They can add symbolic detail to the Moon, ascendant, and planetary placements, but no nakshatra label defines a person's character or fate. Explain the symbolism gently and relate it back to the complete chart and the visitor's own choices.\n\nनक्षत्र वैदिक पद्धति में निरयण राशि-पथ के सत्ताईस चंद्र-खंड हैं। वे चंद्र, लग्न और ग्रह-स्थितियों में प्रतीकात्मक विवरण जोड़ सकते हैं, लेकिन कोई नक्षत्र किसी व्यक्ति के चरित्र या भाग्य को अकेले परिभाषित नहीं करता। इसके प्रतीकों को सरलता से समझाएँ और पूरी कुंडली तथा व्यक्ति के अपने निर्णयों से जोड़ें।""",
    ),
    _record(
        "remedies",
        "Optional spiritual practices",
        "remedies practices",
        """Optional spiritual practices can be offered as low-pressure personal routines, such as gratitude, prayer, meditation, charitable service, journal reflection, or a simple family ritual that fits the visitor's beliefs. They must never be presented as required, costly, guaranteed to change an outcome, or a replacement for professional help.\n\nवैकल्पिक आध्यात्मिक अभ्यास व्यक्ति की आस्था के अनुसार कृतज्ञता, प्रार्थना, ध्यान, सेवा, लेखन या सरल पारिवारिक अनुष्ठान जैसे हल्के और स्वैच्छिक रूप में सुझाए जा सकते हैं। इन्हें अनिवार्य, महँगा, परिणाम बदलने की गारंटी या विशेषज्ञ सहायता का विकल्प कभी नहीं बताना चाहिए।""",
    ),
    _record(
        "calculation-provenance",
        "Calculation provenance",
        "calculation methodology",
        """This application calculates chart facts with Swiss Ephemeris, a selected Lahiri sidereal setting, the supplied local birth time, coordinates, and time zone. A small change in recorded birth time or location can change house-related results. Calculation provenance should be stated clearly, while traditional interpretation remains separate from the astronomical calculation.\n\nयह अनुप्रयोग कुंडली के तथ्य स्विस एफेमेरिस, चुनी हुई लाहिड़ी निरयण पद्धति, दिए गए स्थानीय जन्म समय, स्थान और समय-क्षेत्र से गणना करता है। जन्म समय या स्थान में छोटा बदलाव भी भाव-संबंधी परिणाम बदल सकता है। गणना की पद्धति स्पष्ट बताई जानी चाहिए और पारंपरिक व्याख्या को खगोलीय गणना से अलग रखा जाना चाहिए।""",
    ),
]
