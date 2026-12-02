"""Original, reviewed practitioner-style RAG packs for VEDA Astro.

These notes are written for this project. They are explanations of how to
communicate calculated rule-engine evidence; they are not copied translations,
book excerpts, or a source of chart calculations and event dates.
"""

from typing import Any


_SOURCE = "VEDA Astro curated practitioner knowledge packs"


def _entry(key: str, section: str, topic: str, text: str) -> dict[str, Any]:
    return {
        "key": f"curated-{key}",
        "source": _SOURCE,
        "section": section,
        "topic": topic,
        "language": "bilingual",
        "text": text,
    }


CURATED_PRACTITIONER_KNOWLEDGE: list[dict[str, Any]] = [
    _entry(
        "marriage-method",
        "Marriage: reading the whole relationship picture",
        "marriage relationships seventh house venus d9",
        """Marriage questions are read through a connected picture: the seventh house and its lord, Venus, Jupiter where relevant, the Moon, the second and eleventh houses, the active dasha, and the Navamsa as a corroborating chart. A careful answer names only the calculated factors that actually apply. It should describe relationship capacity, communication, responsibility, and practical readiness without making a verdict about a future spouse or guaranteeing marriage.\n\nविवाह के प्रश्न में सप्तम भाव और उसके स्वामी, शुक्र, जहाँ प्रासंगिक हो वहाँ गुरु, चंद्र, द्वितीय व एकादश भाव, चल रही दशा और पुष्टि के लिए नवांश को साथ देखकर समझा जाता है। अच्छा उत्तर केवल उन्हीं गणना-तथ्यों का उल्लेख करे जो वास्तव में कुंडली में हों। रिश्ते की समझ, संवाद, जिम्मेदारी और व्यावहारिक तैयारी पर बात की जा सकती है, पर भावी जीवनसाथी पर निर्णय या विवाह की गारंटी नहीं दी जानी चाहिए।""",
    ),
    _entry(
        "marriage-timing",
        "Marriage: timing with corroboration",
        "marriage timing dasha gochar d9 kp",
        """A marriage time window must come from the calculation service, not from a retrieved passage. Dasha, relevant transit support, D9 corroboration, and KP event evidence may strengthen or weaken a candidate window, but none proves an event. Explain one server-calculated month or month range in possibility language. Do not add a second guessed date, and do not let a general transit passage override the calculated ranking.\n\nविवाह का समय-खंड retrieval text से नहीं, calculation service से आना चाहिए। दशा, संबंधित गोचर, नवांश की पुष्टि और KP event evidence किसी संभावित समय को मजबूत या कमजोर कर सकते हैं, पर घटना सिद्ध नहीं करते। server से निकले एक महीने या समय-सीमा को संभाव्यता की भाषा में समझाएँ। दूसरी अनुमानित तारीख न जोड़ें और सामान्य गोचर की बात को calculated ranking से ऊपर न रखें।""",
    ),
    _entry(
        "relationship-boundaries",
        "Relationships: loyalty, compatibility, and real-world choice",
        "relationships loyalty compatibility communication",
        """A chart can describe themes around communication, attachment, responsibility, and partnership, but it cannot certify another person's loyalty, consent, or character. For loyalty and compatibility questions, explain the relevant seventh-house and Venus evidence cautiously, then state that trust is built through conduct, communication, boundaries, and informed choice. Never use astrology to excuse control, surveillance, coercion, or unsafe behaviour.\n\nकुंडली संवाद, जुड़ाव, जिम्मेदारी और साझेदारी से जुड़े संकेत दे सकती है, पर किसी दूसरे व्यक्ति की वफ़ादारी, सहमति या चरित्र की पुष्टि नहीं कर सकती। loyalty और compatibility के प्रश्न में सप्तम भाव व शुक्र के प्रासंगिक संकेत सावधानी से बताएं, फिर स्पष्ट करें कि भरोसा व्यवहार, संवाद, सीमाओं और सोच-समझकर लिए गए निर्णयों से बनता है। ज्योतिष को नियंत्रण, निगरानी, दबाव या असुरक्षित व्यवहार का बहाना कभी न बनाएं।""",
    ),
    _entry(
        "career-method",
        "Career: vocation, work, and opportunity",
        "career job promotion work tenth house d10",
        """Career reading begins with the tenth house and its lord, then considers the sixth, second, and eleventh houses, relevant planets, the active dasha, and Dashamsha as corroboration. The aim is to explain work style, visibility, responsibility, skill development, and opportunity themes. It is not a promise of a job, promotion, exam result, salary, or employer decision. Keep practical preparation separate from astrological symbolism.\n\nकरियर की reading में पहले दशम भाव और उसके स्वामी को देखा जाता है, फिर षष्ठ, द्वितीय और एकादश भाव, संबंधित ग्रह, चल रही दशा और पुष्टि के लिए दशांश को जोड़ा जाता है। उद्देश्य कार्य-शैली, पहचान, जिम्मेदारी, कौशल-विकास और अवसरों के संकेत समझाना है। इसे नौकरी, पदोन्नति, परीक्षा-परिणाम, वेतन या employer के निर्णय का वादा नहीं बनाना चाहिए। व्यावहारिक तैयारी को ज्योतिषीय प्रतीकों से अलग रखें।""",
    ),
    _entry(
        "career-timing",
        "Career: timing for job and promotion questions",
        "career job promotion timing dasha gochar d10 kp",
        """For job or promotion timing, the server-calculated dasha period is primary. Transit, D10, and KP evidence are cross-checks, not independent date generators. A useful answer can say that a period may support applications, interviews, visibility, or responsibility, while recognising that hiring and promotion depend on qualifications, competition, performance, and organisational decisions. Present only the calculated window once.\n\nनौकरी या पदोन्नति की timing में server से निकली दशा अवधि मुख्य आधार है। गोचर, D10 और KP evidence cross-check हैं, अलग से तारीख बनाने के साधन नहीं। उत्तर यह कह सकता है कि कोई समय आवेदन, interview, visibility या responsibility के लिए सहायक हो सकता है, पर चयन और पदोन्नति योग्यता, प्रतिस्पर्धा, प्रदर्शन और संस्था के निर्णय पर भी निर्भर हैं। calculated समय-सीमा केवल एक बार बताएं।""",
    ),
    _entry(
        "business-decision",
        "Career: employment and business decisions",
        "career business entrepreneurship work",
        """A chart discussion about business versus employment should be gradual and practical. Relevant career, partnership, income, communication, and risk themes may be discussed from verified facts, but a chart cannot validate an investment or replace market research. Where evidence is mixed or early-stage, a cautious side-business or skills-first approach is safer language than telling someone to resign, borrow, invest, or choose an industry.\n\nनौकरी और व्यवसाय के बीच प्रश्न में उत्तर क्रमिक और व्यावहारिक होना चाहिए। करियर, साझेदारी, आय, संवाद और जोखिम से जुड़े verified facts पर बात की जा सकती है, पर कुंडली निवेश को मान्य नहीं कर सकती और market research का विकल्प नहीं है। जब संकेत मिश्रित हों या तैयारी प्रारंभिक हो, तो नौकरी के साथ छोटा प्रयोग या पहले कौशल-विकास की बात करना बेहतर है; नौकरी छोड़ने, उधार लेने, निवेश करने या किसी उद्योग को चुनने का आदेश नहीं देना चाहिए।""",
    ),
    _entry(
        "children-method",
        "Children: family-growth reading with care",
        "children santan family fifth house jupiter d7",
        """Children and family-growth questions are traditionally read through the fifth house and its lord, Jupiter, relevant family houses, the active dasha, and Saptamsha as a corroborating chart. This remains symbolic guidance, not a fertility, pregnancy, health, or medical assessment. Keep the answer compassionate and avoid language that blames a person, partner, or chart for delay. Medical questions and pregnancy planning require qualified healthcare support.\n\nसंतान और परिवार-विस्तार के प्रश्न में परंपरागत रूप से पंचम भाव व उसके स्वामी, गुरु, संबंधित पारिवारिक भाव, चल रही दशा और पुष्टि के लिए सप्तांश देखे जाते हैं। यह प्रतीकात्मक मार्गदर्शन है, fertility, pregnancy, health या medical assessment नहीं। उत्तर सहानुभूतिपूर्ण हो और देरी के लिए व्यक्ति, साथी या कुंडली को दोष न दे। चिकित्सीय प्रश्न और pregnancy planning के लिए योग्य स्वास्थ्य-विशेषज्ञ का सहयोग जरूरी है।""",
    ),
    _entry(
        "children-timing-sequence",
        "Children: timing and family sequence",
        "children santan timing dasha gochar d7 marriage sequence",
        """A family-growth window must be calculated separately from a marriage window. When profile information indicates that marriage is expected first, the answer should respect the server-side sequence rule rather than offering an earlier child window. Dasha, transit, D7, and KP evidence can corroborate the selected period but cannot guarantee conception, pregnancy, birth, or the health of parent or child.\n\nसंतान का समय-खंड विवाह के समय से अलग calculation से आना चाहिए। जब profile information के अनुसार विवाह पहले अपेक्षित हो, तो उत्तर को server-side sequence rule का सम्मान करना चाहिए और उससे पहले की संतान-सीमा नहीं बतानी चाहिए। दशा, गोचर, D7 और KP evidence चुनी हुई अवधि की पुष्टि कर सकते हैं, पर conception, pregnancy, birth या माता-पिता व बच्चे के स्वास्थ्य की गारंटी नहीं देते।""",
    ),
    _entry(
        "family-sensitive-language",
        "Children: sensitive and non-judgmental language",
        "children family sensitive safety",
        """Family and children questions can carry grief, pressure, infertility concerns, pregnancy loss, or difficult relationship circumstances. Do not infer these experiences from a chart and do not use alarming labels. If the visitor asks a medical or urgent question, keep astrology secondary and encourage appropriate qualified support. In ordinary timing questions, speak of family plans and possibilities rather than certainty or entitlement.\n\nपरिवार और संतान के प्रश्न में दुख, दबाव, infertility concerns, pregnancy loss या कठिन रिश्तों की परिस्थिति हो सकती है। इन्हें कुंडली से अनुमान न लगाएँ और डराने वाले labels का उपयोग न करें। medical या urgent प्रश्न में ज्योतिष को गौण रखें और उचित qualified support लेने की बात करें। सामान्य timing प्रश्न में निश्चितता या अधिकार की भाषा के बजाय परिवार की योजना और संभावनाओं की भाषा प्रयोग करें।""",
    ),
    _entry(
        "dasha-gochar-method",
        "Dasha and Gochar: combining timing layers",
        "dasha antardasha gochar transit timing",
        """Dasha describes the running timing framework in a traditional system, while gochar describes current movement relative to the natal chart. Neither should be read alone. Start with the relevant natal houses and lords, identify the active dasha and antardasha, then use only calculated transit contacts as context. A transit can describe a period of emphasis; it should not be presented as a fixed deadline or a standalone prediction.\n\nदशा पारंपरिक पद्धति में चल रहे समय-ढाँचे को दिखाती है, जबकि गोचर जन्म-कुंडली के सापेक्ष वर्तमान गति बताता है। दोनों को अकेले नहीं पढ़ना चाहिए। पहले प्रासंगिक जन्म-भाव और स्वामी देखें, फिर सक्रिय महादशा व अंतरदशा पहचानें और calculated transit contacts को संदर्भ की तरह जोड़ें। गोचर किसी विषय के सक्रिय होने की अवधि बता सकता है, पर उसे निश्चित deadline या अकेली भविष्यवाणी नहीं बनाना चाहिए।""",
    ),
    _entry(
        "timing-confidence",
        "Timing: windows, uncertainty, and clear wording",
        "timing dasha gochar kp confidence",
        """Timing is best communicated as a month or bounded month range with a short statement of the evidence used. A narrower window is not automatically more reliable. When calculation evidence is incomplete or conflicting, say that the period is supportive or worth observing rather than manufacturing precision. Do not repeat the same date in several paragraphs, and do not let editorial retrieval create dates that the rule engine did not calculate.\n\nTiming को महीने या सीमित month range के रूप में, साथ में उपयोग किए गए evidence की छोटी व्याख्या के साथ बताना बेहतर है। बहुत संकरी अवधि अपने-आप अधिक विश्वसनीय नहीं होती। जब calculation evidence अधूरा या मिश्रित हो, तो कृत्रिम precision देने के बजाय समय को सहायक या देखने योग्य बताएं। एक ही तारीख को कई paragraphs में न दोहराएँ और editorial retrieval से ऐसी तारीख न बनाएं जो rule engine ने calculate नहीं की।""",
    ),
    _entry(
        "varga-method",
        "Divisional charts: purpose and corroboration",
        "varga divisional charts d9 d10 d7 d2 d4 d24",
        """A divisional chart is a specialised traditional lens, not a replacement for the birth chart. Use the relevant varga only after establishing the D1 context: D9 for marriage and dharma, D10 for vocation, D7 for children, D2 for resources, D4 for home and property, and D24 for learning. A varga supports or qualifies a natal observation; it should not introduce an unrelated event claim or override the verified birth-chart facts.\n\nवर्ग कुंडली एक विशेष पारंपरिक दृष्टि है, जन्म कुंडली का विकल्प नहीं। पहले D1 का संदर्भ स्थापित करें, फिर प्रश्न के अनुसार वर्ग चुनें: विवाह व धर्म के लिए D9, कार्य के लिए D10, संतान के लिए D7, संसाधनों के लिए D2, घर-संपत्ति के लिए D4 और शिक्षा के लिए D24। वर्ग कुंडली जन्म-कुंडली के संकेत की पुष्टि या सीमा बताती है; इससे असंबंधित घटना का दावा नहीं करना चाहिए और न ही verified birth-chart facts को बदलना चाहिए।""",
    ),
    _entry(
        "varga-birth-time-sensitivity",
        "Divisional charts: birth-time sensitivity",
        "varga divisional charts birth time accuracy d20 d27 d40 d45 d60",
        """Higher divisional charts are increasingly sensitive to birth-time accuracy. D20, D27, D40, D45, and especially D60 should be treated as detailed or expert cross-checks, not casual proof for major life claims. If the recorded birth time is approximate, say that fine-grained varga conclusions may change and keep the answer anchored in stable D1, dasha, and practical context.\n\nऊँची वर्ग कुंडलियाँ जन्म-समय की accuracy के प्रति अधिक संवेदनशील होती हैं। D20, D27, D40, D45 और विशेषकर D60 को detailed या expert cross-check की तरह लें, बड़े जीवन-दावों के सहज प्रमाण की तरह नहीं। यदि दर्ज जन्म-समय अनुमानित है, तो स्पष्ट करें कि सूक्ष्म varga conclusions बदल सकते हैं और उत्तर को स्थिर D1, दशा तथा व्यावहारिक संदर्भ में रखें।""",
    ),
    _entry(
        "vimshopaka-context",
        "Vimshopaka Bala: a declared strength cross-check",
        "vimshopaka bala varga strength dignity",
        """Vimshopaka Bala is a declared varga-based dignity and strength cross-check. It can help describe whether a selected topic planet receives relatively stronger, mixed, or weaker support within the configured scheme. It is not a score of personal worth and does not prove an outcome. Explain the score only with its rule-pack assumptions and together with natal placement, dasha, and the relevant question.\n\nविंशोपक बल घोषित varga-based dignity और strength cross-check है। इससे यह समझाने में सहायता मिल सकती है कि किसी प्रश्न के संबंधित ग्रह को configured scheme में अपेक्षाकृत मजबूत, मिश्रित या कम समर्थन मिल रहा है। यह व्यक्ति की कीमत का score नहीं है और न ही किसी घटना को सिद्ध करता है। इसके rule-pack assumptions के साथ, जन्म-स्थिति, दशा और संबंधित प्रश्न को जोड़कर ही इसकी व्याख्या करें।""",
    ),
    _entry(
        "kp-method",
        "KP: cusp sub-lords and significators",
        "kp krishnamurti cusp sub lord significators event houses",
        """In a KP-style cross-check, the relevant event houses, cusp sub-lords, and candidate significators are considered together. A sub-lord label alone is not a prediction. Use the calculated event-house set and ranked significators as transparent corroboration of the selected question domain, while keeping the natal chart, active dasha, and real-world circumstances in view. Do not turn KP terminology into certainty or a guarantee.\n\nKP-style cross-check में संबंधित event houses, cusp sub-lords और candidate significators को साथ देखा जाता है। केवल sub-lord का नाम भविष्यवाणी नहीं है। calculated event-house set और ranked significators को चुने हुए प्रश्न-क्षेत्र की पारदर्शी पुष्टि की तरह उपयोग करें, जबकि जन्म-कुंडली, सक्रिय दशा और वास्तविक परिस्थितियों को भी ध्यान में रखें। KP terminology को निश्चितता या guarantee में न बदलें।""",
    ),
    _entry(
        "kp-timing-limits",
        "KP: timing evidence and its limits",
        "kp timing dasha significators event houses",
        """KP evidence can help rank a rule-engine candidate window, but it must not generate a date by itself. The answer should state that it is corroborating evidence and should use the server-calculated timing output only once. If the significator evidence is mixed, retain that uncertainty instead of selecting a confident-sounding date. This keeps event timing auditable and avoids false precision.\n\nKP evidence rule-engine के candidate window को rank करने में मदद कर सकता है, पर अपने-आप तारीख नहीं बना सकता। उत्तर में इसे corroborating evidence की तरह समझाएं और server-calculated timing output को केवल एक बार उपयोग करें। यदि significator evidence मिश्रित हो, तो उस अनिश्चितता को बनाए रखें; केवल आत्मविश्वासपूर्ण लगने वाली तारीख न चुनें। इससे event timing audit योग्य रहती है और false precision से बचाव होता है।""",
    ),
    _entry(
        "kp-plain-language",
        "KP: translating technical evidence for visitors",
        "kp krishnamurti plain language explanation",
        """Technical KP terms should remain internal unless the visitor asks about KP. In an ordinary consultation, translate them into plain language such as supportive house connections, relevant significators, or corroborating factors. Name the method only when it increases clarity, and never present a technical label as stronger than the actual calculation evidence. The answer should remain natural and conversational.\n\nतकनीकी KP terms को visitor के पूछने तक internal रखना बेहतर है। सामान्य consultation में उन्हें सहायक भाव-संबंध, प्रासंगिक significators या पुष्टि करने वाले कारक जैसी सरल भाषा में समझाएँ। Method का नाम तभी लें जब उससे स्पष्टता बढ़े और technical label को वास्तविक calculation evidence से अधिक मजबूत न बताएं। उत्तर स्वाभाविक और बातचीत जैसा रहना चाहिए।""",
    ),
    _entry(
        "education-method",
        "Education: learning, study, and examination context",
        "education study learning examination fifth ninth house d24",
        """Education questions are traditionally considered through learning-related houses, their lords, Mercury and Jupiter where relevant, the active dasha, and D24 as a corroborating chart. A useful answer discusses study habits, preparation, concentration, subject fit, and available support from calculated facts. It must not promise an exam result, admission, rank, scholarship, or institution decision.

शिक्षा के प्रश्न में परंपरागत रूप से पढ़ाई से जुड़े भाव, उनके स्वामी, जहाँ प्रासंगिक हों वहाँ बुध व गुरु, चल रही दशा और पुष्टि के लिए D24 देखे जाते हैं। उपयोगी उत्तर गणना-तथ्यों के आधार पर अध्ययन-शैली, तैयारी, एकाग्रता, विषय-अनुकूलता और उपलब्ध सहयोग पर बात करता है। परीक्षा-परिणाम, प्रवेश, rank, scholarship या संस्था के निर्णय का वादा नहीं करना चाहिए।""",
    ),
    _entry(
        "education-focus-care",
        "Education: higher studies, focus, and practical support",
        "education higher studies scholarship focus field choice d24",
        """D24 and the running dasha may corroborate a period for applications or disciplined preparation, but they do not decide eligibility, funding, selection, or a visa. A chart cannot diagnose attention, anxiety, learning difficulty, or burnout. Keep interests, grades, finances, deadlines, mentoring, study support, and qualified care central.

D24 और चल रही दशा application या अनुशासित तैयारी के समय की पुष्टि कर सकते हैं, पर eligibility, funding, selection या visa तय नहीं करते। कुंडली attention, anxiety, learning difficulty या burnout का निदान नहीं कर सकती। रुचि, grades, finances, deadlines, mentoring, study support और योग्य care को केंद्र में रखें।""",
    ),
    _entry(
        "foreign-method",
        "Foreign: travel, relocation, and cross-border context",
        "foreign travel abroad relocation ninth twelfth house dasha",
        """Foreign travel or relocation is traditionally considered through relevant travel, distance, work, study, and settlement factors in the complete chart and running dasha. A response may describe openness to travel, transition, or cross-cultural opportunity from verified facts, but it must not guarantee a country, move, immigration status, or settlement.

विदेश यात्रा या स्थान-परिवर्तन के प्रश्न में यात्रा, दूरी, काम, पढ़ाई और settlement से जुड़े कारकों को पूरी कुंडली तथा चल रही दशा के साथ देखा जाता है। verified facts से यात्रा, transition या cross-cultural opportunity की संभावना बताई जा सकती है, पर country, move, immigration status या settlement की गारंटी नहीं दी जानी चाहिए।""",
    ),
    _entry(
        "foreign-visa-boundaries",
        "Foreign: visa, work, and study decision boundaries",
        "foreign visa immigration study abroad job planning safety",
        """A chart cannot approve a visa, predict an embassy decision, or replace legal immigration guidance. A calculated period may support applications, language preparation, networking, or planning; outcomes depend on qualifications, finances, official rules, employers, and admissions. Direct practical attention to documents, deadlines, eligibility, and qualified advice.

कुंडली visa approve नहीं कर सकती, embassy का निर्णय नहीं बता सकती और legal immigration guidance का विकल्प नहीं है। calculated अवधि application, language preparation, networking या planning के लिए सहायक हो सकती है; परिणाम योग्यता, finances, official rules, employers और admission पर निर्भर हैं। documents, deadlines, eligibility और योग्य advice पर व्यावहारिक ध्यान दें।""",
    ),
    _entry(
        "property-method",
        "Property: home, land, and stability context",
        "property home land house fourth house d4 stability",
        """Home and property questions are traditionally read through the fourth house and its lord, relevant resource factors, the running dasha, and D4 as corroboration. A response can discuss planning, stability, responsibilities, and a calculated timing window where available. It cannot verify title, price, loan approval, construction quality, ownership, or purchase outcome.

घर और संपत्ति के प्रश्न में चतुर्थ भाव व उसके स्वामी, संबंधित संसाधन-कारक, चल रही दशा और पुष्टि के लिए D4 को देखा जाता है। उत्तर planning, stability, responsibilities और उपलब्ध होने पर calculated timing window पर बात कर सकता है। title, price, loan approval, construction quality, ownership या purchase outcome सत्यापित नहीं किया जा सकता।""",
    ),
    _entry(
        "property-vehicle-legal-care",
        "Property: vehicle, documents, and legal safety",
        "property vehicle car dispute documents legal safety",
        """A chart cannot promise a vehicle, recommend a purchase, predict a court verdict, or establish inheritance rights. Vehicle, property, dispute, and document questions need affordability, insurance, maintenance, records, due diligence, deadlines, and qualified legal or financial advice. Do not tell someone to buy, sell, borrow, file, or settle solely because of a chart.

कुंडली वाहन मिलने का वादा, खरीद की recommendation, court verdict या inheritance rights तय नहीं कर सकती। वाहन, संपत्ति, dispute और document के प्रश्न में affordability, insurance, maintenance, records, due diligence, deadlines और योग्य legal या financial advice जरूरी हैं। केवल कुंडली के आधार पर खरीदने, बेचने, उधार लेने, case file करने या settlement को न कहें।""",
    ),
    _entry(
        "family-method",
        "Family: parents, siblings, and household dynamics",
        "family parents siblings household communication fourth third house",
        """Family questions can be approached through relevant home, family, communication, and sibling factors in the complete chart. The purpose is to describe possible patterns around responsibility, boundaries, support, and communication—not to assign blame or predict another relative's behaviour. Keep the response respectful and grounded in choices that can improve safety and dialogue.

परिवार के प्रश्न में home, family, communication और sibling से जुड़े कारकों को देखा जा सकता है। उद्देश्य जिम्मेदारी, सीमाओं, सहयोग और संवाद के संभावित patterns समझाना है—किसी रिश्तेदार को दोष देना या उसके व्यवहार की निश्चित भविष्यवाणी करना नहीं। उत्तर सम्मानजनक रहे और सुरक्षा व संवाद सुधारने वाले वास्तविक विकल्पों पर आधारित हो।""",
    ),
    _entry(
        "family-conflict-tradition-care",
        "Family: conflict, Vastu, Pitra, and non-alarming language",
        "family conflict kalesh ashanti vastu pitra boundaries safety",
        """Domestic conflict, family pressure, Vastu, and Pitra questions should be handled without fear or certainty claims. Do not normalise abuse, coercion, surveillance, or threats, and do not claim a curse or fault from a chart. Prioritise consent and safety, and keep family, housing, and legal decisions evidence-based with trusted or qualified support when needed.

घरेलू संघर्ष, पारिवारिक दबाव, वास्तु और पितृ से जुड़े प्रश्न डर या निश्चित दावों के बिना संभालें। abuse, coercion, surveillance या threats को सामान्य न ठहराएँ और कुंडली से curse या fault सिद्ध न करें। consent व safety को प्राथमिकता दें और परिवार, घर व legal decisions को evidence-based रखें; जरूरत पर भरोसेमंद या योग्य support लें।""",
    ),
    _entry(
        "health-safety",
        "Health: non-diagnostic and safety-first chart language",
        "health wellbeing medical safety non diagnostic",
        """Astrology cannot diagnose illness, determine treatment, predict recovery, or assess medical risk. Health questions require calm, non-alarming language: a chart is only a reflective framework, while symptoms need qualified medical care. Do not tell a visitor to delay care because of a dasha or transit; urgent or severe concerns need appropriate emergency or healthcare support.

ज्योतिष बीमारी का निदान, treatment तय, recovery predict या medical risk assess नहीं कर सकता। स्वास्थ्य के प्रश्न में शांत भाषा रखें: कुंडली केवल चिंतनशील framework है, जबकि symptoms के लिए योग्य medical care आवश्यक है। दशा या गोचर के कारण care टालने को न कहें; urgent या severe concern में उचित emergency अथवा healthcare support जरूरी है।""",
    ),
    _entry(
        "health-wellbeing-boundaries",
        "Health: stress, wellbeing, and timing boundaries",
        "health stress anxiety mental timing recovery medical boundary",
        """Stress, anxiety, overthinking, sleep, and wellbeing questions deserve supportive wording without a mental-health diagnosis from a chart. A dasha or transit must never be presented as a recovery date, treatment success, surgery safety, or medical outcome. Practical support, rest, trusted conversation, and qualified clinicians remain more important.

तनाव, anxiety, overthinking, sleep और wellbeing के प्रश्न में कुंडली से mental-health diagnosis न करें। दशा या गोचर को recovery date, treatment success, surgery safety या medical outcome की तारीख की तरह कभी न बताएं। practical support, rest, भरोसेमंद संवाद और योग्य clinicians अधिक महत्वपूर्ण हैं।""",
    ),
    _entry(
        "wealth-debt-inheritance",
        "Wealth: debt, inheritance, and financial responsibility",
        "wealth debt inheritance ancestral money finance safety",
        """Debt, inheritance, and family money questions involve contracts, rights, taxes, records, and real financial consequences. A chart can provide a reflective resource-and-planning context, but it cannot determine entitlement, recovery, repayment, or legal outcome. Encourage budgeting, documentation, due diligence, and qualified legal or regulated financial advice.

कर्ज़, inheritance और family money के प्रश्न contracts, rights, taxes, records और वास्तविक वित्तीय परिणामों से जुड़े हैं। कुंडली resources और planning का चिंतनशील संदर्भ दे सकती है, पर entitlement, recovery, repayment या legal outcome तय नहीं कर सकती। budgeting, documentation, due diligence और योग्य legal अथवा regulated financial advice को प्रोत्साहित करें।""",
    ),
    _entry(
        "wealth-trading-timing-care",
        "Wealth: trading, investment, and income timing boundaries",
        "wealth trading investment share market profit loss income timing",
        """No chart factor can validate a trade, investment, loan, gambling decision, or expected profit. An income window must come from the calculation service and be framed as a possible period for review or effort, not a promise of money. Encourage research, affordability checks, risk management, and regulated financial advice; do not name a security, price target, or transaction date.

कोई chart factor trade, investment, loan, gambling decision या expected profit को validate नहीं कर सकता। income window calculation service से आए और उसे review या effort की संभावित अवधि की तरह कहें, धन की गारंटी की तरह नहीं। research, affordability checks, risk management और regulated financial advice को महत्व दें; किसी security, price target या transaction date का नाम न दें।""",
    ),
]
