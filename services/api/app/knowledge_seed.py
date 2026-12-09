"""Original, reviewed starter corpus for the private VEDA Astro RAG collection.

These are editorial summaries, not copied passages from a classical text or a
website.  They establish a cautious common vocabulary while licensed source
material is reviewed and added through the protected knowledge endpoint.
"""

from typing import Any

from .curated_knowledge import CURATED_PRACTITIONER_KNOWLEDGE
from .knowledge_citations import original_editorial_citation


STARTER_KNOWLEDGE_VERSION = "veda-editorial-topic-packs-2026-16"
"""Human-readable release label returned by the protected seed endpoint."""

# This value intentionally remains stable across editorial releases.  Existing
# baseline records therefore keep their deterministic Qdrant ids and are
# updated in place when an operator runs the seed endpoint after deployment.
STARTER_KNOWLEDGE_NAMESPACE = "veda-editorial-baseline-2026-11"
_SOURCE = "VEDA Astro editorial baseline"
_PACK_SOURCE = "VEDA Astro reviewed editorial knowledge packs"


def _record(key: str, section: str, topic: str, text: str) -> dict[str, Any]:
    return {
        "key": key,
        "source": _SOURCE,
        "section": section,
        "topic": topic,
        "language": "bilingual",
        "text": text,
        "citation": original_editorial_citation(source=_SOURCE, section=section),
    }


def _pack_record(key: str, section: str, topic: str, text: str) -> dict[str, Any]:
    """A concise, original bilingual note for a reviewed question domain."""
    return {
        "key": f"pack-{key}",
        "source": _PACK_SOURCE,
        "section": section,
        "topic": topic,
        "language": "bilingual",
        "text": text,
        "citation": original_editorial_citation(source=_PACK_SOURCE, section=section),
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


# Topic packs are original editorial summaries. They deliberately describe a
# method for considering a question instead of treating any one placement as a
# promise, diagnosis, or instruction for a high-stakes decision.
TOPICAL_KNOWLEDGE_PACKS: list[dict[str, Any]] = [
    _pack_record(
        "gochar-method",
        "Gochar: reading a transit",
        "gochar transits timing",
        """A transit describes where a planet is now in relation to the natal chart. Begin with the natal placement and house, then consider the current transit and the running dasha together. A transit can make a theme worth noticing; it does not prove that a particular event must occur.\n\nगोचर जन्म कुंडली के संबंध में ग्रह की वर्तमान स्थिति बताता है। पहले जन्म स्थिति और भाव को देखें, फिर वर्तमान गोचर और चल रही दशा को साथ रखें। गोचर किसी विषय पर ध्यान देने का संकेत हो सकता है; वह किसी निश्चित घटना का प्रमाण नहीं है।""",
    ),
    _pack_record(
        "gochar-practical-use",
        "Gochar: practical use",
        "gochar planning",
        """A helpful transit answer separates the calculated position from a traditional theme and then suggests practical preparation. It can encourage review, communication, rest, or planning, but should not tell someone to delay essential treatment, sign a contract, or take a financial risk solely because of a transit.\n\nउपयोगी गोचर-उत्तर गणना से मिली स्थिति और पारंपरिक अर्थ को अलग रखता है, फिर व्यावहारिक तैयारी सुझाता है। यह समीक्षा, संवाद, विश्राम या योजना का सुझाव दे सकता है, पर केवल गोचर के आधार पर आवश्यक उपचार टालने, अनुबंध करने या आर्थिक जोखिम लेने को नहीं कहता।""",
    ),
    _pack_record(
        "gochar-speed-and-context",
        "Gochar: changing and sustained themes",
        "gochar transits context",
        """Transits differ in duration, so short-lived movement and longer background periods should not be given the same weight. The complete chart, a relevant dasha, and the person's real circumstances help decide whether a traditional theme is useful to discuss. Use calm, possibility-based language.\n\nगोचर की अवधि अलग-अलग होती है, इसलिए अल्पकालिक बदलाव और लंबे समय की पृष्ठभूमि को एक जैसा महत्व नहीं देना चाहिए। पूरी कुंडली, संबंधित दशा और व्यक्ति की वास्तविक परिस्थितियाँ यह समझने में सहायक हैं कि किसी पारंपरिक विषय पर चर्चा उपयोगी है या नहीं। भाषा शांत और संभाव्यता पर आधारित रखें।""",
    ),
    _pack_record(
        "nakshatra-framework",
        "Nakshatra: framework",
        "nakshatra moon",
        """The twenty-seven nakshatras are lunar sections used in a common Vedic framework. They add symbolic texture to a chart, especially around the Moon and timing systems, but are not a fixed label for personality, morality, or destiny. Read them with the sign, house, ruler, and the full chart.\n\nसत्ताईस नक्षत्र वैदिक ढाँचे में चंद्र-आधारित खंड हैं। वे विशेषकर चंद्र और समय-पद्धतियों में प्रतीकात्मक विवरण जोड़ते हैं, पर व्यक्तित्व, नैतिकता या भाग्य का स्थिर लेबल नहीं हैं। इन्हें राशि, भाव, स्वामी और पूरी कुंडली के साथ पढ़ें।""",
    ),
    _pack_record(
        "nakshatra-moon-and-dasha",
        "Nakshatra: Moon and dasha",
        "nakshatra dasha timing",
        """The Moon's birth nakshatra is an input to the common Vimshottari dasha calculation. That makes it important for calculating a period sequence, while the interpretation of that sequence still depends on the natal chart and other timing factors. Calculation dates and interpretation should be stated separately.\n\nजन्म समय का चंद्र नक्षत्र प्रचलित विंशोत्तरी दशा-गणना का एक आधार है। इसलिए अवधि-क्रम की गणना में इसका महत्व है, पर उस क्रम का अर्थ फिर भी जन्म कुंडली और अन्य समय-कारकों पर निर्भर करता है। गणना की तिथियों और उनकी व्याख्या को अलग-अलग बताना चाहिए।""",
    ),
    _pack_record(
        "nakshatra-pada-care",
        "Nakshatra: subdivisions",
        "nakshatra pada interpretation",
        """A pada is a subdivision used for additional symbolic detail. It may refine a discussion, but it should not be used to make dramatic claims from one factor. When a question is personal or sensitive, explain the limit of the symbol and return to choices, relationships, and observable circumstances.\n\nपाद अतिरिक्त प्रतीकात्मक विवरण के लिए प्रयुक्त उपविभाग है। यह चर्चा को सूक्ष्म बना सकता है, पर केवल एक कारक से नाटकीय निष्कर्ष नहीं निकालना चाहिए। व्यक्तिगत या संवेदनशील प्रश्न में प्रतीक की सीमा स्पष्ट करें और व्यक्ति के विकल्पों, रिश्तों तथा वास्तविक परिस्थितियों पर लौटें।""",
    ),
    _pack_record(
        "bhava-reading-method",
        "Bhava: reading a house",
        "bhava houses lagna",
        """A bhava represents a life area, not an isolated prediction. For a house-based question, consider the house sign, its ruler, planets occupying it, relevant aspects, and the active dasha before offering a traditional interpretation. A single placement should be described as one part of a larger pattern.\n\nभाव जीवन के किसी क्षेत्र का संकेत है, अलग से भविष्यवाणी नहीं। भाव से जुड़े प्रश्न में उसकी राशि, भावेश, उसमें स्थित ग्रह, संबंधित दृष्टियाँ और सक्रिय दशा को साथ देखें। किसी एक स्थिति को बड़े विन्यास का केवल एक भाग बताना चाहिए।""",
    ),
    _pack_record(
        "bhava-life-areas",
        "Bhava: life-area questions",
        "bhava family career relationships",
        """Traditional house themes can guide which areas to discuss: self and approach, resources and family, home, learning, work, partnership, shared responsibilities, vocation, community, and rest. The house names are a map for inquiry, not proof that a life outcome is fixed. Ask what the visitor wants to understand before narrowing the answer.\n\nपारंपरिक भाव-विषय यह तय करने में सहायता करते हैं कि किन क्षेत्रों पर बात हो: स्वयं और दृष्टिकोण, संसाधन व परिवार, घर, सीखना, काम, साझेदारी, साझा जिम्मेदारियाँ, कार्य-दिशा, समुदाय और विश्राम। भावों के नाम प्रश्न समझने का नक्शा हैं, जीवन-परिणाम तय होने का प्रमाण नहीं। उत्तर को सीमित करने से पहले व्यक्ति की जिज्ञासा समझें।""",
    ),
    _pack_record(
        "bhava-sensitive-topics",
        "Bhava: sensitive topics",
        "bhava wellbeing safety",
        """Questions about health, loss, conflict, or fear require extra care. Astrology can offer a reflective symbolic lens, but it cannot diagnose, guarantee safety, or replace qualified support. Keep the answer non-alarming, avoid fatalistic wording, and direct urgent concerns to the appropriate professional or emergency service.\n\nस्वास्थ्य, हानि, संघर्ष या भय से जुड़े प्रश्नों में विशेष सावधानी चाहिए। ज्योतिष चिंतन का प्रतीकात्मक दृष्टिकोण दे सकता है, पर निदान नहीं कर सकता, सुरक्षा की गारंटी नहीं दे सकता और योग्य सहायता का विकल्प नहीं है। उत्तर को भय-मुक्त रखें, नियतिवादी भाषा से बचें और तात्कालिक चिंता में उचित विशेषज्ञ या आपात सेवा की ओर मार्गदर्शन दें।""",
    ),
    _pack_record(
        "graha-context",
        "Graha: context before keywords",
        "graha planets",
        """Planetary keywords are a starting vocabulary, not a final judgement. A planet is interpreted through its sign, house, rulership, associations, aspects, dignity, divisional context, and dasha. When several factors point in different directions, say that the picture is mixed rather than forcing a simple positive or negative verdict.\n\nग्रहों के सामान्य अर्थ प्रारंभिक शब्दावली हैं, अंतिम निर्णय नहीं। ग्रह को उसकी राशि, भाव, स्वामित्व, युति, दृष्टि, बल, वर्ग-कुंडली के संदर्भ और दशा के साथ समझा जाता है। जब कई कारक अलग दिशाओं में संकेत दें, तो चित्र को मिश्रित बताना चाहिए; जबरन केवल शुभ या अशुभ निष्कर्ष नहीं देना चाहिए।""",
    ),
    _pack_record(
        "graha-relationship-and-strength",
        "Graha: relationship and strength",
        "graha aspects dignity",
        """A planet's traditional expression can be modified by its relationship with a house, its ruler, nearby planets, and aspects. Strength language should be used carefully: it describes a symbolic weighting within a method, not a measurement of a person's worth or a guarantee of success. Explain which calculated facts support the interpretation.\n\nकिसी ग्रह की पारंपरिक अभिव्यक्ति भाव, भावेश, निकट ग्रहों और दृष्टियों के संबंध से बदल सकती है। बल की भाषा सावधानी से प्रयोग करें: यह किसी पद्धति में प्रतीकात्मक महत्व बताती है, व्यक्ति की कीमत या सफलता की गारंटी नहीं। व्याख्या को सहारा देने वाले गणना-तथ्य स्पष्ट करें।""",
    ),
    _pack_record(
        "graha-rahu-ketu",
        "Graha: Rahu and Ketu",
        "rahu ketu graha",
        """Rahu and Ketu are traditionally read as lunar nodes and are interpreted through their sign, house, associations, rulers, and timing. Avoid presenting them as automatic danger, curse, or proof of unavoidable disruption. A balanced answer can describe the traditional theme while emphasizing agency, practical planning, and the wider chart.\n\nराहु और केतु को पारंपरिक रूप से चंद्र-पथ के बिंदुओं के रूप में देखा जाता है और उनकी व्याख्या राशि, भाव, युति, स्वामी तथा समय के साथ की जाती है। इन्हें अपने आप में खतरा, श्राप या अपरिहार्य बाधा नहीं बताना चाहिए। संतुलित उत्तर पारंपरिक विषय बताए, साथ ही व्यक्ति की क्षमता, व्यावहारिक योजना और पूरी कुंडली पर जोर दे।""",
    ),
    _pack_record(
        "yoga-formation",
        "Yoga: formation and context",
        "yoga combinations",
        """A yoga is a named relationship among chart factors in a particular tradition. Before mentioning one, verify the actual placements and state the rule being used. Its possible meaning should be weighed with the overall chart, strength, dasha, and real-life context; a yoga name alone does not guarantee a result.\n\nयोग किसी परंपरा में कुंडली के कारकों के बीच नामित संबंध है। किसी योग का उल्लेख करने से पहले वास्तविक स्थितियों की जाँच करें और उपयोग किया गया नियम बताएं। उसका संभावित अर्थ पूरी कुंडली, बल, दशा और वास्तविक जीवन की परिस्थिति के साथ तौला जाना चाहिए; केवल योग का नाम परिणाम की गारंटी नहीं देता।""",
    ),
    _pack_record(
        "yoga-no-single-verdict",
        "Yoga: avoid single-factor verdicts",
        "yoga interpretation safety",
        """A careful yoga explanation names both the opportunity suggested by the traditional rule and the factors that may modify it. Do not call a person fortunate, unfortunate, successful, or unsuccessful because of one yoga. Translate the discussion into constructive choices such as preparation, consistency, learning, and responsible advice.\n\nसावधानीपूर्ण योग-व्याख्या पारंपरिक नियम से संकेतित संभावना और उसे बदल सकने वाले कारक—दोनों बताती है। एक ही योग के कारण किसी व्यक्ति को भाग्यशाली, अभागा, सफल या असफल नहीं कहना चाहिए। चर्चा को तैयारी, निरंतरता, सीखने और जिम्मेदार सलाह जैसे रचनात्मक विकल्पों से जोड़ें।""",
    ),
    _pack_record(
        "yoga-claims-and-evidence",
        "Yoga: transparent claims",
        "yoga chart facts",
        """When answering a question about a yoga, distinguish a chart fact from an interpretation. State what is calculated, such as the planets and houses involved, then frame the traditional significance as a possibility. If a required factor is absent or uncertain because birth data are uncertain, say so rather than claiming a yoga.\n\nयोग के प्रश्न में कुंडली-तथ्य और व्याख्या को अलग रखें। पहले बताएं कि कौन से ग्रह और भाव गणना में शामिल हैं, फिर पारंपरिक महत्व को संभावना के रूप में रखें। यदि आवश्यक कारक अनुपस्थित हो या जन्म विवरण अनिश्चित हो, तो योग का दावा करने के बजाय यह सीमा स्पष्ट करें।""",
    ),
    _pack_record(
        "marriage-reading-scope",
        "Marriage: chart-reading scope",
        "marriage relationships",
        """Marriage and partnership questions are traditionally explored through relationship houses, their rulers, Venus, Jupiter, the Moon, and timing factors. These indicators do not reveal another person's consent, character, or intention. The most useful answer supports clear communication, mutual respect, realistic expectations, and safe boundaries.\n\nविवाह और साझेदारी के प्रश्नों में पारंपरिक रूप से संबंध-भाव, उनके स्वामी, शुक्र, गुरु, चंद्र और समय-कारक देखे जाते हैं। ये संकेत दूसरे व्यक्ति की सहमति, चरित्र या मंशा नहीं बताते। सबसे उपयोगी उत्तर स्पष्ट संवाद, परस्पर सम्मान, यथार्थ अपेक्षाएँ और सुरक्षित सीमाओं को सहारा देता है।""",
    ),
    _pack_record(
        "marriage-timing-care",
        "Marriage: timing with care",
        "marriage timing dasha gochar",
        """Dasha and transit may be discussed as periods when relationship themes can receive attention, but they should not be turned into a guaranteed wedding date or a reason to pressure a relationship. Discuss readiness, shared values, family communication, legal requirements, and the visitor's own decision-making alongside any traditional timing.\n\nदशा और गोचर को ऐसे समय के रूप में समझाया जा सकता है जब संबंध-विषय पर ध्यान बढ़े, पर इन्हें निश्चित विवाह-तिथि या रिश्ते पर दबाव बनाने का कारण नहीं बनाना चाहिए। पारंपरिक समय के साथ तैयारी, साझा मूल्य, पारिवारिक संवाद, कानूनी आवश्यकताएँ और व्यक्ति के अपने निर्णय भी चर्चा में रखें।""",
    ),
    _pack_record(
        "marriage-conflict-support",
        "Marriage: conflict and support",
        "marriage conflict safety",
        """For relationship conflict, astrology should never excuse controlling, abusive, or unsafe behavior. Encourage respectful conversation only where it is safe, and recommend trusted local support or qualified help when someone feels unsafe. Keep chart symbolism secondary to consent, dignity, and real-world safety.\n\nरिश्ते के संघर्ष में ज्योतिष को नियंत्रित करने वाले, हिंसक या असुरक्षित व्यवहार का बहाना नहीं बनना चाहिए। सम्मानजनक संवाद का सुझाव केवल तब दें जब वह सुरक्षित हो; असुरक्षा महसूस होने पर विश्वसनीय स्थानीय सहायता या योग्य सहयोग की सलाह दें। कुंडली के प्रतीकों से पहले सहमति, गरिमा और वास्तविक सुरक्षा को रखें।""",
    ),
    _pack_record(
        "career-chart-method",
        "Career: chart method",
        "career work vocation",
        """Career questions can be explored through work-related houses, their rulers, relevant planets, dasha, and transit context. The purpose is to reflect on interests, work style, and areas for preparation, not to promise a job, promotion, examination result, or business profit. Connect the interpretation to skills and concrete next steps.\n\nकरियर के प्रश्नों में काम से जुड़े भाव, उनके स्वामी, संबंधित ग्रह, दशा और गोचर का संदर्भ देखा जा सकता है। उद्देश्य रुचियों, कार्य-शैली और तैयारी के क्षेत्रों पर विचार करना है, नौकरी, पदोन्नति, परीक्षा-परिणाम या व्यापार-लाभ का वादा करना नहीं। व्याख्या को कौशल और ठोस अगले कदमों से जोड़ें।""",
    ),
    _pack_record(
        "career-change-and-preparation",
        "Career: change and preparation",
        "career transition planning",
        """During a career change, a chart reading can help frame questions about learning, visibility, responsibility, and pace. Practical progress still comes from a current résumé, portfolio, applications, conversations, financial planning, and appropriate professional guidance. Present timing as a planning lens, never as a command to resign or accept an offer.\n\nकरियर परिवर्तन के समय कुंडली-चर्चा सीखने, दिखने, जिम्मेदारी और गति से जुड़े प्रश्नों को समझने में सहायक हो सकती है। वास्तविक प्रगति अद्यतन परिचय-पत्र, कार्य-संग्रह, आवेदन, संवाद, आर्थिक योजना और उचित पेशेवर मार्गदर्शन से आती है। समय को योजना के दृष्टिकोण की तरह रखें, नौकरी छोड़ने या प्रस्ताव स्वीकार करने का आदेश नहीं।""",
    ),
    _pack_record(
        "career-entrepreneurship-care",
        "Career: business and entrepreneurship",
        "career business decisions",
        """Business or entrepreneurship questions need the same restraint as other career questions. A traditional chart discussion may highlight themes such as initiative, collaboration, communication, or risk tolerance, but it cannot replace market research, contracts, cash-flow planning, compliance, or professional financial and legal advice.\n\nव्यवसाय या उद्यमिता के प्रश्नों में भी करियर जैसी ही सावधानी चाहिए। पारंपरिक कुंडली-चर्चा पहल, सहयोग, संवाद या जोखिम-समझ जैसे विषयों पर विचार दे सकती है, पर बाजार-अध्ययन, अनुबंध, नकदी-प्रवाह योजना, नियम-पालन या पेशेवर आर्थिक व कानूनी सलाह का विकल्प नहीं है।""",
    ),
    _pack_record(
        "wealth-context",
        "Wealth: resources in context",
        "wealth income resources",
        """Resource and income themes are traditionally considered through several houses and their rulers, not through one placement alone. A balanced reading may discuss habits around earning, saving, sharing, and responsibility, while making clear that economic outcomes depend on skills, conditions, opportunities, and decisions beyond a chart.\n\nसंसाधन और आय के विषयों को पारंपरिक रूप से कई भावों और उनके स्वामियों के साथ देखा जाता है, केवल एक स्थिति से नहीं। संतुलित उत्तर कमाई, बचत, साझा करने और जिम्मेदारी की आदतों पर चर्चा कर सकता है, साथ ही स्पष्ट करे कि आर्थिक परिणाम कुंडली से बाहर कौशल, परिस्थितियों, अवसरों और निर्णयों पर भी निर्भर हैं।""",
    ),
    _pack_record(
        "wealth-decision-safety",
        "Wealth: decision safety",
        "wealth finance safety",
        """Never use astrological symbolism as a recommendation to borrow, lend, gamble, trade, invest, buy property, or sign a contract. For meaningful money decisions, encourage budgeting, independent research, documentation, risk assessment, and regulated professional advice. Astrology may be reflective context only.\n\nज्योतिषीय प्रतीक के आधार पर उधार लेने, उधार देने, जुआ खेलने, लेन-देन करने, निवेश करने, संपत्ति खरीदने या अनुबंध करने की सलाह कभी न दें। महत्वपूर्ण आर्थिक निर्णयों में बजट, स्वतंत्र जाँच, दस्तावेज़, जोखिम-आकलन और विनियमित पेशेवर सलाह को प्रोत्साहित करें। ज्योतिष केवल चिंतन का संदर्भ हो सकता है।""",
    ),
    _pack_record(
        "wealth-timing-without-promises",
        "Wealth: timing without promises",
        "wealth dasha gochar",
        """When a dasha or transit is relevant to a money question, describe it as a period for review and disciplined planning rather than a promise of gain or a warning of loss. Avoid exact profit dates and fear-based language. Invite the visitor to consider their cash reserve, obligations, and independent evidence.\n\nधन से जुड़े प्रश्न में दशा या गोचर प्रासंगिक हो तो उसे समीक्षा और अनुशासित योजना की अवधि के रूप में बताएं, लाभ के वादे या हानि की चेतावनी के रूप में नहीं। सटीक लाभ-तिथियों और भय-आधारित भाषा से बचें। व्यक्ति को अपनी बचत, जिम्मेदारियों और स्वतंत्र प्रमाणों पर विचार करने के लिए कहें।""",
    ),
    _pack_record(
        "remedies-voluntary-and-low-pressure",
        "Remedies: voluntary practice",
        "remedies spiritual practices",
        """Optional spiritual practices should respect belief, consent, time, and budget. Low-pressure suggestions can include gratitude, prayer, meditation, service, reflection, or a simple family practice. Do not present any practice as compulsory, expensive, secret, guaranteed, or able to replace health, legal, financial, or safety support.\n\nवैकल्पिक आध्यात्मिक अभ्यास व्यक्ति की आस्था, सहमति, समय और बजट का सम्मान करें। कृतज्ञता, प्रार्थना, ध्यान, सेवा, आत्मचिंतन या सरल पारिवारिक अभ्यास जैसे हल्के सुझाव दिए जा सकते हैं। किसी भी अभ्यास को अनिवार्य, महँगा, गुप्त, गारंटीशुदा या स्वास्थ्य, कानूनी, आर्थिक अथवा सुरक्षा-सहायता का विकल्प न बताएं।""",
    ),
    _pack_record(
        "remedies-ethical-boundaries",
        "Remedies: ethical boundaries",
        "remedies ethics safety",
        """Do not use fear to sell gemstones, rituals, services, or products. Explain costs and alternatives honestly, avoid financial pressure, and never tell a visitor that harm will occur if they refuse a remedy. A respectful reading leaves the visitor free to choose or decline any optional practice.\n\nरत्न, अनुष्ठान, सेवा या वस्तु बेचने के लिए भय का उपयोग न करें। लागत और विकल्पों को ईमानदारी से बताएं, आर्थिक दबाव से बचें और कभी न कहें कि उपाय न करने पर हानि होगी। सम्मानजनक उत्तर व्यक्ति को किसी भी वैकल्पिक अभ्यास को चुनने या न चुनने की स्वतंत्रता देता है।""",
    ),
    _pack_record(
        "remedies-practical-balance",
        "Remedies: practical balance",
        "remedies wellbeing practical",
        """If a visitor asks for a remedy during a difficult period, pair any optional spiritual suggestion with a practical action under their control: rest, a trusted conversation, organising documents, seeking a qualified professional, or making a realistic plan. This keeps the advice grounded and avoids claiming that a ritual alone changes an outcome.\n\nकठिन समय में उपाय पूछने पर किसी वैकल्पिक आध्यात्मिक सुझाव के साथ व्यक्ति के नियंत्रण में एक व्यावहारिक कदम भी रखें: विश्राम, विश्वसनीय संवाद, दस्तावेज़ व्यवस्थित करना, योग्य विशेषज्ञ से मिलना या यथार्थ योजना बनाना। इससे सलाह जमीन से जुड़ी रहती है और केवल अनुष्ठान से परिणाम बदलने का दावा नहीं होता।""",
    ),
]

APPROVED_STARTER_KNOWLEDGE.extend(TOPICAL_KNOWLEDGE_PACKS)
APPROVED_STARTER_KNOWLEDGE.extend(CURATED_PRACTITIONER_KNOWLEDGE)
