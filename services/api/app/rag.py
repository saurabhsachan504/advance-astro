from uuid import NAMESPACE_URL, uuid4, uuid5
from typing import Any, Iterable
import re
import httpx
from fastapi import HTTPException
from .config import Settings
from .knowledge_citations import normalize_citation_metadata, require_publishable_citation

COLLECTION = "astro_knowledge"

# Keep query enrichment and ranking deterministic. The model receives only
# approved editorial passages after this step; it does not decide which source
# is trustworthy by itself.
RETRIEVAL_VERSION = "topic-hybrid-v2"

# These topic groups are intentionally compact and describe editorial domains,
# not predictions. They let retrieval favour the knowledge pack that matches a
# visitor's actual question while retaining a safe fallback when no match exists.
_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "gochar": ("gochar", "transit", "transits", "गोचर", "वर्तमान ग्रह", "ग्रहों की स्थिति"),
    "dasha": ("dasha", "vimshottari", "mahadasha", "antardasha", "दशा", "महादशा", "अंतरदशा", "विंशोत्तरी"),
    "nakshatra": ("nakshatra", "नक्षत्र", "जन्म नक्षत्र"),
    "lagna": ("lagna", "ascendant", "house", "houses", "birth chart", "kundli", "kundali", "लग्न", "भाव", "कुंडली", "जन्म कुंडली"),
    "planets": ("planet", "planets", "grah", "grahon", "ग्रह", "ग्रहों", "सूर्य", "चंद्र", "शनि", "राहु", "केतु"),
    "yoga": ("yoga", "yog", "dosha", "योग", "दोष", "राजयोग", "मंगल दोष"),
    "relationships": ("marriage", "relationship", "relationships", "vivah", "shadi", "shaadi", "rishta", "partner", "wife", "husband", "spouse", "life partner", "jeevan-saathi", "jeevansathi", "jeevan sathi", "inter-caste", "interfaith", "manglik", "nadi", "bhakoot", "love", "love life", "ex", "crush", "breakup", "patch-up", "dating", "commitment", "compatibility", "no contact", "no-contact", "engagement", "ego clash", "married life", "extra-marital", "emotional bond", "pyaar", "विवाह", "शादी", "रिश्त", "जीवनसाथी", "पत्नी", "पति", "मांगलिक", "नाड़ी", "भकूट"),
    "children": ("child", "children", "baby", "santan", "bachcha", "bachche", "bachchon", "pregnancy", "fertility", "बच्च", "संतान", "गर्भ"),
    "career": ("career", "job", "work", "business", "profession", "promotion", "naukri", "startup", "rajyog", "high position", "office", "boss", "colleague", "colleagues", "interview", "civil services", "upsc", "defence", "defense", "police", "judiciary", "court service", "it", "tech", "technology", "software", "developer", "engineer", "mnc", "multinational", "remote job", "hometown", "family business", "salary hike", "appraisal", "layoff", "internship", "permanent offer", "freelancing", "leadership", "management", "mentor", "side income", "job gap", "medical field", "healthcare field", "media", "acting", "creative field", "sales", "marketing", "engineering", "manufacturing", "logistics", "entrepreneur", "करियर", "नौकरी", "व्यवसाय", "काम", "पदोन्नति", "राजयोग", "साक्षात्कार", "कार्यालय"),
    "wealth": ("wealth", "money", "finance", "financial", "investment", "income", "salary", "paisa", "crorepati", "ameer", "rich", "dhan", "dhana", "laabh", "labh", "profit", "loss", "losses", "trading", "trade", "karz", "debt", "udhar", "paitrik", "inheritance", "ancestral wealth", "mutual fund", "sip", "emi", "expense", "credit card", "personal loan", "stock", "stocks", "bank balance", "arthik", "kharche", "धन", "आय", "निवेश", "पैसा", "वेतन", "लाभ", "हानि", "ट्रेडिंग", "कर्ज़", "कर्ज", "उधार", "पैतृक"),
    "education": ("education", "study", "studies", "exam", "examination", "higher studies", "scholarship", "stream", "field change", "padhai", "focus", "10th", "12th", "neet", "jee", "cat", "gate", "ielts", "toefl", "gre", "ca", "cs", "cma", "ctet", "net", "शिक्षा", "पढ़ाई", "परीक्षा", "स्कॉलरशिप"),
    "foreign": ("foreign", "visa", "abroad", "overseas", "immigration", "relocation", "videsh", "country", "passport", "citizenship", "pr", "work permit", "onsite", "विदेश", "वीज़ा", "प्रवास", "देश"),
    "property": ("property", "home", "house", "vehicle", "car", "gaadi", "ghar", "home loan", "rental", "builder", "renovation", "griha pravesh", "संपत्ति", "घर", "वाहन", "गाड़ी"),
    "family": ("family", "parents", "parent", "mother", "father", "siblings", "sibling", "brother", "sister", "mata", "pita", "bhai", "behen", "sasural", "in-laws", "in laws", "kalesh", "ashanti", "matbhed", "vastu", "pitra", "परिवार", "माता", "पिता", "भाई", "बहन", "ससुराल", "कलह", "अशांति", "मतभेद", "वास्तु", "पितृ"),
    "health": ("health", "wellbeing", "well-being", "illness", "disease", "recovery", "anxiety", "stress", "mental", "overthinking", "swasth", "bimari", "sehat", "treatment", "doctor", "hospital", "medicine", "surgery", "checkup", "स्वास्थ्य", "बीमारी", "चिंता", "तनाव", "मानसिक"),
    "legal": ("legal", "court", "case", "lawyer", "police", "bail", "jail", "custody", "alimony", "maintenance", "notice", "defamation", "blackmail", "cyber crime", "cybercrime", "कानूनी", "अदालत", "मुकदमा", "वकील", "पुलिस", "जमानत", "जेल", "हिरासत", "भरण-पोषण", "मानहानि"),
    "varga": ("navamsa", "dashamsa", "saptamsa", "hora", "drekkana", "chaturthamsha", "dwadashamsha", "shodashamsha", "vimshamsha", "siddhamsha", "bhamsa", "trimshamsha", "khavedamsha", "akshavedamsha", "shashtiamsha", "divisional chart", "d-chart", "d9", "d10", "d7", "d2", "d3", "d4", "d12", "d16", "d20", "d24", "d27", "d30", "d40", "d45", "d60", "वर्ग", "नवांश", "दशांश", "सप्तमांश", "षष्ट्यांश"),
    "kp": ("kp", "krishnamurti", "sub-lord", "sub lord", "cusp", "significator", "केपी", "कृष्णमूर्ति", "सब-लॉर्ड", "कस्प"),
    "jaimini": ("jaimini", "chara karaka", "atmakaraka", "darakaraka", "rashi drishti", "chara dasha", "जैमिनी", "चर कारक", "आत्मकारक", "दाराकारक", "राशि दृष्टि", "चर दशा"),
    "ashtakavarga": ("ashtakavarga", "bindu", "sarvashtakavarga", "bhinna ashtakavarga", "अष्टकवर्ग", "बिंदु", "सर्वाष्टकवर्ग", "भिन्नाष्टकवर्ग"),
    "muhurat": ("muhurat", "muhurta", "auspicious time", "shubh muhurat", "मुहूर्त", "शुभ मुहूर्त"),
    "remedies": ("remedy", "remedies", "upay", "practice", "practices", "mantra", "gemstone", "rudraksha", "neelam", "pukhraj", "numerology", "ishta devta", "lucky day", "lucky number", "धातु", "उपाय", "मंत्र", "साधना"),
}

_TOPIC_PAYLOAD_TERMS: dict[str, tuple[str, ...]] = {
    "gochar": ("gochar", "transit"),
    "dasha": ("dasha",),
    "nakshatra": ("nakshatra",),
    "lagna": ("lagna", "house"),
    "planets": ("planet",),
    "yoga": ("yoga", "dosha"),
    "relationships": ("relationship", "marriage", "partnership"),
    "children": ("children", "child", "santan", "pregnancy"),
    "career": ("career", "work", "business"),
    "wealth": ("wealth", "money", "finance", "income", "resource"),
    "education": ("education", "study", "exam", "scholarship"),
    "foreign": ("foreign", "visa", "abroad", "relocation"),
    "property": ("property", "home", "vehicle", "car"),
    "family": ("family", "parent", "sibling", "domestic", "household", "vastu", "pitra"),
    "health": ("health", "wellbeing", "medical", "stress", "mental"),
    "legal": ("legal", "court", "case", "lawyer", "police", "dispute"),
    "varga": ("varga", "divisional", "navamsa", "dashamsa", "saptamsa"),
    "kp": ("kp", "krishnamurti", "sub-lord", "cusp", "significator"),
    "jaimini": ("jaimini", "chara karaka", "atmakaraka", "darakaraka", "rashi drishti", "chara dasha"),
    "ashtakavarga": ("ashtakavarga", "bindu", "sarvashtakavarga", "bhinna ashtakavarga"),
    "muhurat": ("muhurat", "muhurta", "auspicious time", "shubh muhurat"),
    "remedies": ("remed", "spiritual practice"),
}

# Dasha and Gochar are timing layers which can accompany any life domain. The
# remaining groups are primary subjects. A relationship-timing passage must not
# become a cited career source merely because both mention a dasha.
_PRIMARY_SUBJECT_TOPICS = frozenset({
    "lagna", "planets", "yoga", "relationships", "children", "career", "wealth",
    "education", "foreign", "property", "family", "health", "legal", "varga", "kp", "jaimini", "ashtakavarga", "muhurat", "remedies", "nakshatra",
})

_TOPIC_EXPANSIONS: dict[str, str] = {
    "gochar": "gochar transit current planetary movement वर्तमान गोचर",
    "dasha": "vimshottari dasha mahadasha antardasha विंशोत्तरी दशा महादशा अंतरदशा",
    "nakshatra": "birth nakshatra moon जन्म नक्षत्र चंद्र",
    "lagna": "birth chart lagna houses ascendant kundli लग्न भाव कुंडली",
    "planets": "planets graha planetary dignity ग्रह ग्रहों की स्थिति",
    "yoga": "yoga dosha combination योग दोष ग्रह योग",
    "relationships": "marriage relationship partnership विवाह रिश्ते साझेदारी",
    "children": "children santan family growth fifth house jupiter d7 संतान पंचम भाव गुरु सप्तमांश",
    "career": "career work job business technology software MNC family business करियर नौकरी व्यवसाय तकनीक",
    "wealth": "wealth money finance income धन आय वित्त",
    "education": "education higher studies examination scholarship d24 शिक्षा परीक्षा उच्च शिक्षा",
    "foreign": "foreign visa abroad relocation travel विदेश वीज़ा प्रवास",
    "property": "property home vehicle d4 घर संपत्ति वाहन",
    "family": "family parents siblings domestic harmony vastu pitra परिवार माता पिता भाई बहन घरेलू सामंजस्य वास्तु पितृ",
    "health": "health wellbeing medical safety stress mental health स्वास्थ्य कुशलता चिकित्सा सुरक्षा तनाव",
    "legal": "legal court case dispute lawyer police bail custody settlement boundaries कानूनी अदालत मुकदमा विवाद वकील पुलिस जमानत",
    "varga": "divisional chart varga D2 D3 D4 D7 D9 D10 D12 D16 D20 D24 D27 D30 D40 D45 D60 hora drekkana shashtiamsha वर्ग नवांश दशांश षष्ट्यांश",
    "kp": "kp krishnamurti cusp sub lord significator केपी कृष्णमूर्ति सब लॉर्ड",
    "jaimini": "jaimini chara karaka atmakaraka darakaraka rashi drishti chara dasha जैमिनी चर कारक आत्मकारक दाराकारक राशि दृष्टि",
    "ashtakavarga": "ashtakavarga bindu sarvashtakavarga bhinna ashtakavarga अष्टकवर्ग बिंदु सर्वाष्टकवर्ग",
    "muhurat": "muhurat auspicious time panchang tithi nakshatra muhurta मुहूर्त शुभ समय पंचांग तिथि नक्षत्र",
    "remedies": "remedies optional spiritual practice उपाय वैकल्पिक अभ्यास",
}

_TOKEN_PATTERN = re.compile(r"[a-z0-9]+|[\u0900-\u097f]+", re.IGNORECASE)
_LEXICAL_STOP_WORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "how", "i", "in", "is", "it", "me", "my", "of", "on", "or", "the", "to", "what", "with", "you", "your",
    "का", "की", "के", "को", "में", "से", "और", "या", "क्या", "कैसे", "है", "हैं", "मेरा", "मेरी", "मेरे", "आप", "अपनी", "अपने", "यह", "वह", "पर", "लिए", "साथ", "समझना", "चाहिए",
})


def _topic_keyword_matches(query: str, keyword: str) -> bool:
    """Match short Latin abbreviations as words, never as prose substrings."""
    if re.fullmatch(r"[a-z0-9]+", keyword):
        return re.search(rf"(?<![a-z0-9]){re.escape(keyword)}(?![a-z0-9])", query) is not None
    return keyword in query


def infer_topics(query: str) -> tuple[str, ...]:
    """Classify a visitor question into safe editorial retrieval domains."""
    lowered = query.casefold()
    return tuple(
        topic for topic, keywords in _TOPIC_KEYWORDS.items()
        if any(_topic_keyword_matches(lowered, keyword) for keyword in keywords)
    )


def expand_query(query: str, topics: tuple[str, ...] | None = None) -> str:
    """Preserve the visitor question while adding stable multilingual concepts."""
    resolved_topics = topics if topics is not None else infer_topics(query)
    concepts = " ".join(_TOPIC_EXPANSIONS[topic] for topic in resolved_topics)
    return f"{query}\nRelevant astrology concepts: {concepts}" if concepts else query


def _meaningful_terms(text: str) -> set[str]:
    return {
        term.casefold()
        for term in _TOKEN_PATTERN.findall(text)
        if len(term) > 1 and term.casefold() not in _LEXICAL_STOP_WORDS
    }


def _query_language(query: str) -> str:
    return "hi" if re.search(r"[\u0900-\u097f]", query) else "en"


def _matches_topics(record: dict[str, Any], topics: tuple[str, ...]) -> bool:
    if not topics:
        return True
    payload_topic = " ".join(str(record.get(field) or "") for field in ("section", "topic")).casefold()
    query_subjects = set(topics) & _PRIMARY_SUBJECT_TOPICS
    record_subjects = {
        topic
        for topic in _PRIMARY_SUBJECT_TOPICS
        if any(term in payload_topic for term in _TOPIC_PAYLOAD_TERMS[topic])
    }
    # A question about timing layers alone (gochar/dasha) should cite their
    # general packs, not an arbitrary life-domain pack which happens to mention
    # those layers, such as marriage timing.
    if not query_subjects and record_subjects:
        return False
    if query_subjects and record_subjects and not (query_subjects & record_subjects):
        return False
    return any(any(term in payload_topic for term in _TOPIC_PAYLOAD_TERMS[topic]) for topic in topics)


def _is_strong_external_source_match(record: dict[str, Any], threshold: float) -> bool:
    """Allow an approved public/licensed text through only on a strong semantic hit.

    Historic works are often tagged by their original chapter language rather
    than the modern product taxonomy.  A strict tag-only filter can therefore
    hide an otherwise excellent page for a normal visitor question.  This
    narrow escape hatch never applies to first-party packs and still requires
    an approved citation plus a score above the ordinary retrieval threshold.
    """
    citation = record.get("citation")
    if not isinstance(citation, dict):
        return False
    if citation.get("source_type") not in {"public_domain", "licensed", "permission_granted"}:
        return False
    if citation.get("approval_status") != "approved":
        return False
    return float(record.get("score") or 0) >= max(threshold + 0.08, 0.35)


def _rerank(query: str, records: list[dict[str, Any]], topics: tuple[str, ...]) -> list[dict[str, Any]]:
    """Combine semantic, multilingual lexical, language, and topic signals.

    This deterministic ranker favours a requested life-domain pack over a
    generic timing pack when a visitor asks about both, such as career plus
    dasha.
    """
    query_terms = _meaningful_terms(query)
    query_subjects = set(topics) & _PRIMARY_SUBJECT_TOPICS
    query_language = _query_language(query)

    def score(record: dict[str, Any]) -> float:
        metadata = " ".join(str(record.get(field) or "") for field in ("section", "topic"))
        metadata_terms = _meaningful_terms(metadata)
        text_terms = _meaningful_terms(str(record.get("text") or ""))
        metadata_overlap = len(query_terms & metadata_terms) / max(len(query_terms), 1)
        text_overlap = len(query_terms & text_terms) / max(len(query_terms), 1)
        lexical_bonus = min(metadata_overlap, 1.0) * 0.12 + min(text_overlap, 1.0) * 0.06

        payload = {"section": record.get("section"), "topic": record.get("topic")}
        record_subjects = {
            topic
            for topic in _PRIMARY_SUBJECT_TOPICS
            if any(term in metadata.casefold() for term in _TOPIC_PAYLOAD_TERMS[topic])
        }
        if query_subjects and record_subjects & query_subjects:
            topic_bonus = 0.20
        elif query_subjects and not record_subjects and _matches_topics(payload, topics):
            topic_bonus = 0.05
        elif topics and _matches_topics(payload, topics):
            topic_bonus = 0.14
        else:
            topic_bonus = 0.0

        language = str(record.get("language") or "bilingual").casefold()
        language_bonus = 0.03 if language in {"bilingual", query_language} else 0.0
        return float(record.get("score") or 0) + topic_bonus + lexical_bonus + language_bonus

    return sorted(records, key=score, reverse=True)

def is_configured(settings: Settings) -> bool:
    """Whether the optional local embedding service is ready for retrieval."""
    return bool(settings.embedding_base_url and settings.embedding_model)


def _candidate_pool_limit(limit: int) -> int:
    """Leave enough Qdrant candidates for deterministic topic reranking."""
    return max(limit * 12, 64)


async def _embed(text: str, settings: Settings) -> list[float]:
    if not is_configured(settings):
        raise HTTPException(status_code=503, detail="Local embedding service is not configured")
    headers = {"Content-Type": "application/json"}
    if settings.embedding_api_key: headers["Authorization"] = f"Bearer {settings.embedding_api_key}"
    try:
        async with httpx.AsyncClient(timeout=40) as client:
            response = await client.post(f"{settings.embedding_base_url.rstrip('/')}/embeddings", headers=headers, json={"model": settings.embedding_model, "input": text})
            response.raise_for_status(); return response.json()["data"][0]["embedding"]
    except (httpx.HTTPError, KeyError, IndexError) as exc:
        raise HTTPException(status_code=502, detail="Local embedding service did not return an embedding") from exc


async def _embed_many(texts: list[str], settings: Settings) -> list[list[float]]:
    if not is_configured(settings):
        raise HTTPException(status_code=503, detail="Local embedding service is not configured")
    headers = {"Content-Type": "application/json"}
    if settings.embedding_api_key:
        headers["Authorization"] = f"Bearer {settings.embedding_api_key}"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{settings.embedding_base_url.rstrip('/')}/embeddings",
                headers=headers,
                json={"model": settings.embedding_model, "input": texts},
            )
            response.raise_for_status()
            values = response.json()["data"]
            vectors = [item["embedding"] for item in sorted(values, key=lambda item: item.get("index", 0))]
            if len(vectors) != len(texts):
                raise ValueError("Embedding response length did not match the submitted knowledge records")
            return vectors
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Local embedding service did not return usable knowledge embeddings") from exc

async def _ensure_collection(vector_size: int, settings: Settings) -> None:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}")
        if response.status_code == 404:
            created = await client.put(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}", json={"vectors": {"size": vector_size, "distance": "Cosine"}})
            created.raise_for_status()
        elif response.is_error: response.raise_for_status()

async def ingest_chunk(
    text: str,
    source: str,
    section: str | None,
    settings: Settings,
    *,
    topic: str | None = None,
    language: str = "bilingual",
    source_url: str | None = None,
    editorial_status: str = "approved",
    citation: dict[str, Any] | None = None,
    record_key: str | None = None,
) -> str:
    normalized_citation = normalize_citation_metadata(
        citation,
        source=source,
        section=section,
        source_url=source_url,
        editorial_status=editorial_status,
    )
    if editorial_status == "approved":
        require_publishable_citation(normalized_citation)
    vector = await _embed(text, settings); await _ensure_collection(len(vector), settings)
    # Source-library chunks are reprocessed after corrections. Give those a
    # deterministic point id so a re-index updates the passage rather than
    # duplicating it in visitor retrieval.
    point_id = str(uuid5(NAMESPACE_URL, f"veda-astro:{record_key}")) if record_key else str(uuid4())
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.put(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}/points", json={"points": [{"id": point_id, "vector": vector, "payload": {"text": text, "source": source, "section": section or "", "topic": topic or "", "language": language, "source_url": normalized_citation.get("source_url") or "", "citation": normalized_citation, "citation_metadata_version": normalized_citation["metadata_version"], "editorial_status": editorial_status, "record_key": record_key or ""}}]})
        response.raise_for_status()
    return point_id


async def ingest_curated_records(records: Iterable[dict[str, Any]], settings: Settings, namespace: str) -> list[str]:
    """Idempotently upsert approved, locally-authored knowledge records in one embedding batch."""
    items = list(records)
    if not items:
        return []
    texts = [str(item["text"]) for item in items]
    vectors = await _embed_many(texts, settings)
    await _ensure_collection(len(vectors[0]), settings)
    points = []
    ids = []
    for item, vector in zip(items, vectors, strict=True):
        record_key = str(item["key"])
        point_id = str(uuid5(NAMESPACE_URL, f"veda-astro:{namespace}:{record_key}"))
        ids.append(point_id)
        citation = normalize_citation_metadata(
            item.get("citation"),
            source=str(item["source"]),
            section=str(item.get("section") or "") or None,
            source_url=str(item.get("source_url") or "") or None,
            editorial_status="approved",
        )
        require_publishable_citation(citation)
        points.append({
            "id": point_id,
            "vector": vector,
            "payload": {
                "text": str(item["text"]),
                "source": str(item["source"]),
                "section": str(item.get("section") or ""),
                "topic": str(item.get("topic") or ""),
                "language": str(item.get("language") or "bilingual"),
                "source_url": str(citation.get("source_url") or ""),
                "citation": citation,
                "citation_metadata_version": citation["metadata_version"],
                "editorial_status": "approved",
                "record_key": record_key,
                "namespace": namespace,
            },
        })
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.put(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}/points", json={"points": points})
        response.raise_for_status()
    return ids

async def retrieve(
    query: str,
    limit: int,
    settings: Settings,
    *,
    minimum_score: float | None = None,
    topics: tuple[str, ...] | None = None,
) -> list[dict]:
    """Return reranked, topic-aware approved knowledge passages."""
    vector = await _embed(query, settings)
    async with httpx.AsyncClient(timeout=30) as client:
        # Fetch a small candidate pool before reranking locally. This keeps the
        # ranking explainable while preserving the vector database as retrieval
        # engine and avoids relying on a provider-specific reranker model.
        # Topic filtering happens after Qdrant returns candidates.  A shallow
        # pool can therefore hide the only relevant editorial pack behind
        # generic semantic matches (especially for short Roman-Hinglish asks
        # such as "interview", "rishta", or "Dhana Yog").  Sixty-four is
        # inexpensive for the present corpus and preserves enough recall for
        # the deterministic domain reranker to do its job.
        candidate_limit = _candidate_pool_limit(limit)
        response = await client.post(
            f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}/points/search",
            json={
                "vector": vector,
                "limit": candidate_limit,
                "with_payload": True,
                # Draft material can be ingested for editorial review, but it
                # must never reach a visitor answer before approval.
                "filter": {"must": [{"key": "editorial_status", "match": {"value": "approved"}}]},
            },
        )
        if response.status_code == 404: return []
        response.raise_for_status()
    threshold = settings.knowledge_min_score if minimum_score is None else minimum_score
    records = [
        {
            "score": item["score"],
            "text": item["payload"].get("text"),
            "source": item["payload"].get("source"),
            "section": item["payload"].get("section"),
            "topic": item["payload"].get("topic"),
            "language": item["payload"].get("language"),
            "source_url": item["payload"].get("source_url"),
            "citation": item["payload"].get("citation"),
            "citation_metadata_version": item["payload"].get("citation_metadata_version"),
            "editorial_status": item["payload"].get("editorial_status"),
        }
        for item in response.json()["result"]
        if item["score"] >= threshold
    ]
    resolved_topics = topics or infer_topics(query)
    topical = [record for record in records if _matches_topics(record, resolved_topics)]
    external_matches = [record for record in records if _is_strong_external_source_match(record, threshold)]
    # An unrelated passage is worse than no passage: it makes an otherwise
    # careful answer look sourced when it is not. Generic questions with no
    # recognised domain may still use the best approved contextual passage.
    selected = topical[:]
    for record in external_matches:
        if record not in selected:
            selected.append(record)
    if resolved_topics and not selected:
        return []
    ranked = _rerank(query, selected or records, resolved_topics)
    # When an approved classic clears the stronger semantic gate, place it
    # first. Otherwise a modern taxonomy bonus could hide it behind generic
    # in-house material even though it is the most relevant original source.
    if external_matches:
        external_ids = {id(record) for record in external_matches}
        external_first = sorted(external_matches, key=lambda record: float(record.get("score") or 0), reverse=True)
        ranked = [*external_first, *(record for record in ranked if id(record) not in external_ids)]
    return ranked[:limit]
