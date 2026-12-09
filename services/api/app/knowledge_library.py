"""Admin-only lifecycle for externally sourced RAG documents.

The existing RAG service indexes only approved passages.  This module adds the
document-side controls that make that promise enforceable: verified source
records, allow-listed downloads, page-level extraction, human review, and
idempotent Qdrant upserts.
"""

from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
import subprocess
import logging
from urllib.parse import urlparse
from uuid import uuid4
import re
from xml.etree import ElementTree

import httpx
from fastapi import HTTPException
from pypdf import PdfReader
from sqlalchemy import delete, select

from .config import Settings
from .database import SessionLocal
from .models import KnowledgeSource, KnowledgeSourceChunk
from .rag import infer_topics, ingest_chunk


logger = logging.getLogger(__name__)


APPROVED_DOWNLOAD_HOSTS = frozenset({"archive.org", "www.archive.org", "commons.wikimedia.org", "upload.wikimedia.org"})
# Archive scans occasionally contain a page above OCRmyPDF's 500-megapixel
# default limit.  800 MP admits the verified high-resolution source pages we
# support while retaining a finite decompression-bomb safeguard.
OCR_MAX_IMAGE_MPIXELS = "800"
BRIHAT_JATAKA_SOURCE = {
    "slug": "brihat-jataka-1885-chidambaram-iyer",
    "work_title": "The Brihat Jataka of Varaha Mihira",
    "author_or_editor": "Varahamihira; N. Chidambaram Iyer",
    "translator": "N. Chidambaram Iyer",
    "edition": "1885 Foster Press edition",
    "publication_year": 1885,
    "text_language": "en",
    "source_type": "public_domain",
    "license_status": "public_domain_verified",
    "source_url": "https://commons.wikimedia.org/wiki/File:The_Brihat_jataka_of_Varaha_Mihira_(IA_b2488442x).pdf",
    "download_url": "https://archive.org/download/b2488442x/b2488442x.pdf",
    "license_reference": "Creative Commons Public Domain Mark 1.0 shown on the verified Wikimedia Commons source record.",
}

# This is the English 1884 Chidambaram Iyer edition, not a Sanskrit-only
# scan. It therefore follows the same private English OCR, quality-review,
# and citation workflow as the existing Brihat Jataka source.
BRIHAT_SAMHITA_SOURCE = {
    "slug": "brihat-samhita-1884-chidambaram-iyer",
    "work_title": "The Brihat Samhita of Varaha Mihira",
    "author_or_editor": "Varahamihira; N. Chidambaram Iyer",
    "translator": "N. Chidambaram Iyer",
    "edition": "1884 South Indian Press edition",
    "publication_year": 1884,
    "text_language": "en",
    "source_type": "public_domain",
    "license_status": "public_domain_verified",
    "source_url": "https://commons.wikimedia.org/wiki/File:The_B%E1%B9%9Bihat_sa%E1%B9%83hit%C3%A2_of_Varaha_Mihira_(IA_b29353130).pdf",
    "download_url": "https://archive.org/download/b29353130/b29353130.pdf",
    "license_reference": "Creative Commons Public Domain Mark 1.0 shown on the verified Wikimedia Commons source record.",
}

# This compact 1900 edition pairs the Sanskrit source with an English
# translation.  It is useful as a complementary natal-reading source, but it
# still follows the same private OCR, quality-check, page-review, and approval
# gates as every other external work.
JATAKA_CHANDRIKA_SOURCE = {
    "slug": "jataka-chandrika-1900-suryanarain-row",
    "work_title": "Jatakachundrika, or Moonlight to Astrology",
    "author_or_editor": "Venkatesha Pandita; B. Suryanarain Row",
    "translator": "B. Suryanarain Row",
    "edition": "1900 edition with original text and English translation",
    "publication_year": 1900,
    "text_language": "en",
    "source_type": "public_domain",
    "license_status": "public_domain_verified",
    "source_url": "https://commons.wikimedia.org/wiki/File:%E0%A4%9C%E0%A4%BE%E0%A4%A4%E0%A4%95%E0%A4%9A%E0%A4%BE%E0%A4%82%E0%A4%A6%E0%A5%8D%E0%A4%B0%E0%A4%BF%E0%A4%95%E0%A4%BE.pdf",
    # Wikimedia's direct file endpoint blocks the server-side HTTP client as
    # crawler traffic.  Internet Archive hosts a scan of the same 1900 edition;
    # the provenance and licence record above remain the authoritative source
    # of truth.
    "download_url": "https://archive.org/download/Astrology_Books_by_B_Suryanarayana_Row/Jataka%20Chandrika%20-%20B%20Suryanarayana%20Row%201900.pdf",
    "license_reference": "Creative Commons Public Domain Mark 1.0 shown on the verified Wikimedia Commons source record.",
}

# This is the 1899 English translation by B. Suryanarain Row.  The source
# scan ends during Chapter III, so its scope is deliberately recorded here and
# in the admin UI; it must never be represented as a complete edition of the
# classical work.
SARVARTHA_CHINTAMANI_SOURCE = {
    "slug": "sarvartha-chintamani-1899-suryanarain-row",
    "work_title": "Sarvartha Chintamani",
    "author_or_editor": "Venkatesa Daivajna; B. Suryanarain Row",
    "translator": "B. Suryanarain Row",
    "edition": "1899 English translation (Chapters I-III only)",
    "publication_year": 1899,
    "text_language": "en",
    "source_type": "public_domain",
    "license_status": "public_domain_verified",
    "source_url": "https://archive.org/details/Astrology_Books_by_B_Suryanarayana_Row",
    "download_url": "https://archive.org/download/Astrology_Books_by_B_Suryanarayana_Row/Sarvartha%20Chintamani%20with%20English%20Translation%20-%20B%20Suryanarayana%20Row%201899.pdf",
    "license_reference": "1899 English translation; public-domain status verified from its publication date and Internet Archive source record. This verified scan contains Chapters I-III only.",
}

# A few Internet Archive records publish a page-addressable DjVu XML text
# layer alongside their PDF.  Use it only when it belongs to the same verified
# source record and preserve the original PDF for private page comparison.
NATIVE_PAGE_TEXT_URLS = {
    SARVARTHA_CHINTAMANI_SOURCE["slug"]: (
        "https://archive.org/download/Astrology_Books_by_B_Suryanarayana_Row/"
        "Sarvartha%20Chintamani%20with%20English%20Translation%20-%20"
        "B%20Suryanarayana%20Row%201899_djvu.xml"
    ),
}

_CANONICAL_ROMAN_NUMERAL = re.compile(
    r"^(?:M{0,3})(?:CM|CD|D?C{0,3})(?:XC|XL|L?X{0,3})(?:IX|IV|V?I{0,3})$"
)


def _chapter_heading_for_source(source: KnowledgeSource, text: str) -> str | None:
    """Read a chapter heading without treating OCR noise as a Roman numeral.

    Sarvartha Chintamani had an earlier OCR-derived ``Chapter ILD`` label.
    Its native text source now supplies future pages, but this guard prevents
    that malformed label from being written again for this source.
    """
    heading = re.search(r"\bCH(?:APTER)?\.?\s*([IVXLCDM]+|\d+)\b", text[:500], re.IGNORECASE)
    if not heading:
        return None
    chapter = heading.group(1).upper()
    if source.slug == SARVARTHA_CHINTAMANI_SOURCE["slug"] and not (
        chapter.isdigit() or _CANONICAL_ROMAN_NUMERAL.fullmatch(chapter)
    ):
        return None
    return f"Chapter {chapter}"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _serialize_source(source: KnowledgeSource, *, include_chunks: bool = False) -> dict:
    payload = {
        "id": source.id, "slug": source.slug, "work_title": source.work_title,
        "author_or_editor": source.author_or_editor, "translator": source.translator,
        "edition": source.edition, "publication_year": source.publication_year,
        "text_language": source.text_language, "source_type": source.source_type,
        "license_status": source.license_status, "source_url": source.source_url,
        "license_reference": source.license_reference, "sha256": source.sha256,
        "file_size_bytes": source.file_size_bytes, "page_count": source.page_count,
        "ocr_available": bool(source.ocr_storage_key), "ocr_sha256": source.ocr_sha256,
        "ocr_page_count": source.ocr_page_count, "text_quality_status": source.text_quality_status,
        "native_text_available": source.slug in NATIVE_PAGE_TEXT_URLS,
        "status": source.status, "reviewer": source.reviewer,
        "reviewed_on": source.reviewed_on.isoformat() if source.reviewed_on else None,
        "review_notes": source.review_notes,
        "created_at": source.created_at.isoformat(),
        "updated_at": source.updated_at.isoformat(),
    }
    if include_chunks:
        with SessionLocal() as db:
            rows = db.scalars(select(KnowledgeSourceChunk).where(KnowledgeSourceChunk.source_id == source.id).order_by(KnowledgeSourceChunk.ordinal)).all()
        payload["chunks"] = [_serialize_chunk(row) for row in rows]
    return payload


def _serialize_chunk(chunk: KnowledgeSourceChunk) -> dict:
    return {
        "id": chunk.id, "ordinal": chunk.ordinal, "raw_text": chunk.raw_text,
        "text": chunk.text, "quality_status": chunk.quality_status,
        "chapter": chunk.chapter, "page_start": chunk.page_start, "page_end": chunk.page_end,
        "topic": chunk.topic, "language": chunk.language, "status": chunk.status,
        "reviewer": chunk.reviewer,
        "reviewed_on": chunk.reviewed_on.isoformat() if chunk.reviewed_on else None,
        "review_notes": chunk.review_notes, "qdrant_point_id": chunk.qdrant_point_id,
    }


def list_sources() -> list[dict]:
    with SessionLocal() as db:
        rows = db.scalars(select(KnowledgeSource).order_by(KnowledgeSource.updated_at.desc())).all()
        counts = {source.id: {"draft": 0, "approved": 0, "indexed": 0, "rejected": 0} for source in rows}
        for chunk in db.scalars(select(KnowledgeSourceChunk)).all():
            if chunk.source_id in counts:
                counts[chunk.source_id][chunk.status] = counts[chunk.source_id].get(chunk.status, 0) + 1
        result = []
        for source in rows:
            item = _serialize_source(source)
            item["chunk_counts"] = counts[source.id]
            result.append(item)
        return result


def get_source(source_id: str) -> dict:
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        payload = _serialize_source(source)
        rows = db.scalars(select(KnowledgeSourceChunk).where(KnowledgeSourceChunk.source_id == source.id).order_by(KnowledgeSourceChunk.ordinal)).all()
        payload["chunks"] = [_serialize_chunk(row) for row in rows]
        return payload


def register_source(payload: dict, *, refresh_failed_download: bool = False) -> dict:
    _validate_source_urls(payload["source_url"], payload["download_url"])
    with SessionLocal() as db:
        existing = db.scalar(select(KnowledgeSource).where(KnowledgeSource.slug == payload["slug"]))
        if existing:
            if refresh_failed_download and existing.status == "download_failed":
                has_chunks = db.scalar(
                    select(KnowledgeSourceChunk.id)
                    .where(KnowledgeSourceChunk.source_id == existing.id)
                    .limit(1)
                )
                if has_chunks is None:
                    existing.download_url = payload["download_url"]
                    existing.status = "registered"
                    existing.text_quality_status = "unassessed"
                    existing.review_notes = "Verified source is registered and ready for a private download."
                    existing.updated_at = _now()
                    db.commit()
                    db.refresh(existing)
            return _serialize_source(existing)
        source = KnowledgeSource(id=str(uuid4()), status="registered", **payload)
        db.add(source)
        db.commit()
        db.refresh(source)
        return _serialize_source(source)


def register_brihat_jataka() -> dict:
    return register_source(BRIHAT_JATAKA_SOURCE)


def register_brihat_samhita() -> dict:
    return register_source(BRIHAT_SAMHITA_SOURCE)


def register_jataka_chandrika() -> dict:
    # Permit a failed, not-yet-extracted registration to receive the verified
    # mirror URL.  Never modify a source once any reviewable content exists.
    return register_source(JATAKA_CHANDRIKA_SOURCE, refresh_failed_download=True)


def register_sarvartha_chintamani() -> dict:
    return register_source(SARVARTHA_CHINTAMANI_SOURCE)


def _validate_source_urls(source_url: str, download_url: str) -> None:
    for value in (source_url, download_url):
        parsed = urlparse(value)
        if parsed.scheme != "https" or not _is_approved_download_host(parsed.hostname):
            raise HTTPException(status_code=422, detail="Knowledge sources must use an approved HTTPS archive host")


def _is_approved_download_host(hostname: str | None) -> bool:
    """Accept Internet Archive's regional CDN, but not lookalike domains."""
    return bool(hostname) and (
        hostname in APPROVED_DOWNLOAD_HOSTS or hostname.endswith(".archive.org")
    )


def _native_page_text_url(source: KnowledgeSource) -> str | None:
    """Return a verified, page-addressable archive text layer when configured."""
    return NATIVE_PAGE_TEXT_URLS.get(source.slug)


def _parse_djvu_xml_pages(document: bytes) -> list[tuple[int, str]]:
    """Convert Internet Archive DjVu XML into one auditable text record per page."""
    try:
        root = ElementTree.fromstring(document)
    except ElementTree.ParseError as exc:
        raise HTTPException(status_code=422, detail="Verified archive native text could not be parsed") from exc
    pages = []
    for page_number, page in enumerate(root.findall("./BODY/OBJECT"), start=1):
        text = " ".join((word.text or "").strip() for word in page.findall(".//WORD")).strip()
        pages.append((page_number, text))
    if not pages:
        raise HTTPException(status_code=422, detail="Verified archive native text contained no page records")
    return pages


def _fetch_native_page_text(url: str) -> list[tuple[int, str]]:
    """Fetch a bounded private copy of a verified Archive DjVu XML text layer."""
    _validate_source_urls(url, url)
    try:
        with httpx.Client(timeout=httpx.Timeout(90, connect=15), follow_redirects=True) as client:
            response = client.get(url)
            response.raise_for_status()
            if not _is_approved_download_host(response.url.host):
                raise HTTPException(status_code=422, detail="Verified archive native text redirected outside the permitted archive hosts")
            if len(response.content) > 32 * 1024 * 1024:
                raise HTTPException(status_code=413, detail="Verified archive native text exceeds the private review size limit")
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Verified archive native text could not be downloaded") from exc
    return _parse_djvu_xml_pages(response.content)


def _document_path(source: KnowledgeSource, settings: Settings) -> Path:
    filename = source.storage_key or f"{source.id}.pdf"
    storage_dir = settings.knowledge_storage_dir.resolve()
    path = (storage_dir / filename).resolve()
    if storage_dir not in path.parents:
        raise HTTPException(status_code=500, detail="Invalid knowledge storage path")
    return path


def _ocr_document_path(source: KnowledgeSource, settings: Settings) -> Path | None:
    """Return the private OCR derivative, never replacing the archived original."""
    if not source.ocr_storage_key:
        return None
    storage_dir = settings.knowledge_storage_dir.resolve()
    path = (storage_dir / source.ocr_storage_key).resolve()
    if storage_dir not in path.parents:
        raise HTTPException(status_code=500, detail="Invalid OCR storage path")
    return path


def _file_sha256(path: Path) -> str:
    digest = sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def begin_download(source_id: str) -> dict:
    """Reserve a source for a background private-PDF download.

    Historic archive files can take longer than a browser proxy allows. The
    small admin request only records the job; the API container then downloads
    directly from the allow-listed archive without a proxy connection held
    open.
    """
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        if source.status == "download_processing":
            raise HTTPException(status_code=409, detail="Private PDF download is already running for this source")
        if source.status in {"indexing", "indexed"}:
            raise HTTPException(status_code=409, detail="An indexed source revision cannot be replaced; register a new revision instead")
        reviewed = db.scalar(select(KnowledgeSourceChunk.id).where(
            KnowledgeSourceChunk.source_id == source_id,
            KnowledgeSourceChunk.status.in_(("approved", "indexed")),
        ))
        if reviewed:
            raise HTTPException(status_code=409, detail="Reviewed chunks cannot be replaced; register a new source revision instead")
        _validate_source_urls(source.source_url, source.download_url)
        source.status = "download_processing"
        source.review_notes = "Verified PDF download is running privately on the server."
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        return _serialize_source(source)


async def download_source(source_id: str, settings: Settings) -> dict:
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        _validate_source_urls(source.source_url, source.download_url)
        source_payload = {"id": source.id, "download_url": source.download_url}

    path = settings.knowledge_storage_dir.resolve() / f"{source_payload['id']}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    digest = sha256()
    written = 0
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(90, connect=15), follow_redirects=True) as client:
            async with client.stream("GET", source_payload["download_url"]) as response:
                response.raise_for_status()
                if not _is_approved_download_host(response.url.host):
                    raise HTTPException(status_code=422, detail="Approved source redirected outside the permitted archive hosts")
                content_type = response.headers.get("content-type", "")
                if "pdf" not in content_type and "octet-stream" not in content_type:
                    raise HTTPException(status_code=422, detail="Approved source download did not return a PDF")
                # Do not expose a downloaded status until this exact final file
                # has passed the PDF parser. An interrupted retry overwrites a
                # previous corrupt file instead of leaving it selectable.
                with path.open("wb") as handle:
                    async for data in response.aiter_bytes():
                        written += len(data)
                        if written > settings.knowledge_max_pdf_bytes:
                            raise HTTPException(status_code=413, detail="Knowledge PDF exceeds the configured size limit")
                        handle.write(data)
                        digest.update(data)
    except HTTPException:
        path.unlink(missing_ok=True)
        raise
    except httpx.HTTPError as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=502, detail="Approved source PDF could not be downloaded") from exc
    except OSError as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Knowledge PDF could not be stored in private storage") from exc

    with path.open("rb") as handle:
        signature = handle.read(5)
    if signature != b"%PDF-":
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="Approved source download is not a valid PDF")
    try:
        # A PDF header alone is not enough: an interrupted file may still begin
        # with %PDF-. Parse its page tree now so extraction cannot later fail
        # with an opaque EOF error.
        page_count = len(PdfReader(str(path)).pages)
    except Exception as exc:  # pypdf has parser-specific exception classes.
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="Approved source download is incomplete or unreadable; please retry") from exc

    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        assert source is not None
        old_ocr_key = source.ocr_storage_key
        source.storage_key = path.name
        source.sha256 = digest.hexdigest()
        source.file_size_bytes = written
        source.page_count = page_count
        source.ocr_storage_key = None
        source.ocr_sha256 = None
        source.ocr_page_count = None
        source.text_quality_status = "unassessed"
        source.status = "downloaded"
        source.updated_at = _now()
        db.execute(delete(KnowledgeSourceChunk).where(KnowledgeSourceChunk.source_id == source_id))
        db.commit()
        db.refresh(source)
        result = _serialize_source(source)
    if old_ocr_key:
        (settings.knowledge_storage_dir.resolve() / old_ocr_key).unlink(missing_ok=True)
    return result


async def run_download_job(source_id: str, settings: Settings) -> None:
    """Finish a private archive download after the browser request has returned."""
    try:
        await download_source(source_id, settings)
    except HTTPException as exc:
        logger.warning("Private PDF download failed for source %s: %s", source_id, exc.detail)
        failure_note = str(exc.detail)
    except Exception:
        logger.exception("Private PDF download crashed for source %s", source_id)
        failure_note = "The private PDF download failed unexpectedly; the verified source can be retried."
    else:
        return

    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is not None and source.status == "download_processing":
            source.status = "download_failed"
            source.text_quality_status = "unassessed"
            source.review_notes = f"Private PDF download did not finish: {failure_note}. Retry the download."
            source.updated_at = _now()
            db.commit()


def _split_page(text: str, max_chars: int = 3200) -> list[str]:
    cleaned = re.sub(r"[ \t]+", " ", text)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    if len(cleaned) < 30:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]
    parts: list[str] = []
    remaining = cleaned
    while len(remaining) > max_chars:
        cut = max(remaining.rfind("\n\n", 0, max_chars), remaining.rfind(". ", 0, max_chars), remaining.rfind(" ", 0, max_chars))
        if cut < max_chars // 2:
            cut = max_chars
        parts.append(remaining[:cut].strip())
        remaining = remaining[cut:].strip()
    if remaining:
        parts.append(remaining)
    return [part for part in parts if len(part) >= 30]


_LONG_MERGED_WORD = re.compile(r"[A-Za-z]{26,}")
_MOJIBAKE = re.compile(r"(?:Â|Ã|â(?:€|€™|€˜|€œ|€))")


def assess_text_quality(pages: list[tuple[int, str]]) -> dict[str, int | float | bool]:
    """Reject a broken PDF text layer before it can become RAG draft content.

    Historical scans often have a nominal text layer that joins whole sentences
    together or contains bad character decoding.  A non-empty extraction is not
    therefore enough evidence that a human can safely review or cite it.
    """
    substantive = [text for _, text in pages if len(text.strip()) >= 80]
    bad_pages = 0
    mojibake = 0
    merged_runs = 0
    for text in substantive:
        page_mojibake = len(_MOJIBAKE.findall(text))
        page_merged_runs = len(_LONG_MERGED_WORD.findall(text))
        space_ratio = sum(character.isspace() for character in text) / max(len(text), 1)
        mojibake += page_mojibake
        merged_runs += page_merged_runs
        if page_mojibake >= 2 or (page_merged_runs >= 2 and space_ratio < 0.10):
            bad_pages += 1
    page_count = len(pages)
    substantive_count = len(substantive)
    bad_ratio = bad_pages / max(substantive_count, 1)
    passed = substantive_count > 0 and bad_ratio <= 0.05
    return {
        "passed": passed,
        "page_count": page_count,
        "substantive_pages": substantive_count,
        "bad_pages": bad_pages,
        "bad_page_ratio": round(bad_ratio, 4),
        "mojibake_markers": mojibake,
        "merged_word_runs": merged_runs,
    }


def _quality_failure_note(quality: dict[str, int | float | bool], method: str) -> str:
    return (
        f"{method} extraction failed the text-quality check: "
        f"{quality['bad_pages']} of {quality['substantive_pages']} substantive pages had merged words or character-decoding errors. "
        "No draft chunks were retained. Run English OCR before review."
    )


_OCR_CHARACTER_REPAIRS = {
    "\u00e2\u20ac\u201d": "\u2014", "\u00e2\u20ac\u201c": "\u2013",
    "\u00e2\u20ac\u02dc": "'", "\u00e2\u20ac\u2122": "'",
    "\u00e2\u20ac\u0153": '"', "\u00e2\u20ac\u009d": '"', "\u00e2\u20ac\u00a6": "\u2026",
    "\u00c2\u00b0": "\u00b0", "\u00c2\u00b7": "\u00b7", "\u00c2 ": " ", "\u00c2": "",
}


def clean_ocr_text(text: str) -> str:
    """Apply only mechanical OCR repairs; never guess at a source rule or number."""
    cleaned = text
    for broken, replacement in _OCR_CHARACTER_REPAIRS.items():
        cleaned = cleaned.replace(broken, replacement)
    cleaned = re.sub(r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])", "", cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def chunk_quality_status(text: str) -> str:
    quality = assess_text_quality([(1, text)])
    if "\u00c2" in text or "\u00c3" in text or "\ufffd" in text or not quality["passed"]:
        return "needs_attention"
    return "passed"


def _automatic_approval_hold_reason(chunk: KnowledgeSourceChunk) -> str | None:
    """Return a reason when a page is too uncertain for unattended publishing.

    This is deliberately conservative.  It does not attempt to invent a word
    when an old scan is ambiguous: a page either has a readable, substantive
    clean OCR result or it stays out of retrieval altogether.
    """
    text = chunk.text.strip()
    words = re.findall(r"[A-Za-z]{2,}", text)
    letters = sum(character.isalpha() for character in text)
    printable = sum(character.isprintable() for character in text)
    if chunk.quality_status != "passed":
        return "the automated text-quality check did not pass"
    if len(words) < 45:
        return "the page has too little substantive English text"
    if letters / max(len(text), 1) < 0.55 or printable / max(len(text), 1) < 0.98:
        return "the page contains too much non-text scan noise"
    if not re.search(r"[.!?;:]", text):
        return "the page has no readable sentence punctuation"
    if _auto_rejection_reason_for_text(text):
        return "the page appears to be non-retrieval material"
    return None


def _auto_rejection_reason_for_text(text: str) -> bool:
    """A second, source-agnostic backstop for trailing indexes and glossaries."""
    opening = text[:600].casefold()
    return re.search(
        r"(?:^|\n)\s*(?:table of contents|contents|index|glossary|errata|copyright)\b",
        opening,
    ) is not None


def _auto_rejection_reason(source: KnowledgeSource, page_number: int, text: str) -> str | None:
    """Keep non-retrieval front matter out of an approved RAG corpus."""
    if source.slug == BRIHAT_JATAKA_SOURCE["slug"] and page_number <= 40:
        return "Automated source pre-screen: cover, introduction, glossary, or index page."
    opening = text[:600].lower()
    markers = ("table of contents", "contents", "index", "copyright", "all rights reserved", "dedicated")
    if any(marker in opening for marker in markers):
        return "Automated source pre-screen: non-retrieval front-matter page."
    return None


def render_source_page(source_id: str, page_number: int, settings: Settings) -> bytes:
    """Render one original PDF page for a private, no-store admin comparison."""
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        if not source.page_count or page_number < 1 or page_number > source.page_count:
            raise HTTPException(status_code=404, detail="Original source page was not found")
        source_path = _document_path(source, settings)
        if not source_path.exists():
            raise HTTPException(status_code=409, detail="Original source PDF is not available in private storage")

    prefix = settings.knowledge_storage_dir.resolve() / f".preview-{source_id}-{page_number}-{uuid4()}"
    output_path = prefix.with_suffix(".png")
    try:
        completed = subprocess.run(
            ["pdftoppm", "-f", str(page_number), "-l", str(page_number), "-r", "144", "-png", "-singlefile", str(source_path), str(prefix)],
            capture_output=True, text=True, timeout=45, check=False,
        )
        if completed.returncode != 0 or not output_path.exists():
            logger.warning("Could not render source page %s for %s: %s", page_number, source_id, (completed.stderr or "").strip())
            raise HTTPException(status_code=422, detail="Original source page preview could not be rendered")
        if output_path.stat().st_size > 12 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="Original source page preview is too large")
        return output_path.read_bytes()
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="PDF page previews are not installed in the API container") from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="Original source page preview timed out") from exc
    finally:
        output_path.unlink(missing_ok=True)


def begin_english_ocr(source_id: str, settings: Settings) -> dict:
    """Reserve one source for a non-blocking private English OCR job."""
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        if source.text_language != "en":
            raise HTTPException(status_code=422, detail="Only English OCR is enabled for this source")
        if source.status == "ocr_processing":
            raise HTTPException(status_code=409, detail="English OCR is already running for this source")
        if source.status == "indexed":
            raise HTTPException(status_code=409, detail="An indexed source cannot be replaced with OCR output")
        reviewed = db.scalar(select(KnowledgeSourceChunk.id).where(
            KnowledgeSourceChunk.source_id == source_id,
            KnowledgeSourceChunk.status.in_(("approved", "indexed")),
        ))
        if reviewed:
            raise HTTPException(status_code=409, detail="Reviewed chunks cannot be replaced by OCR; register a new source revision instead")
        original_path = _document_path(source, settings)
        if not original_path.exists():
            raise HTTPException(status_code=409, detail="Download the verified PDF before running OCR")
        source.status = "ocr_processing"
        source.review_notes = "English OCR is running privately. The original PDF remains unchanged."
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        return _serialize_source(source)


def run_english_ocr(source_id: str, settings: Settings) -> dict:
    """Create a separate, private English OCR PDF from a verified original."""
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        if source.status != "ocr_processing":
            raise HTTPException(status_code=409, detail="English OCR was not queued for this source")
        original_path = _document_path(source, settings)
        if not original_path.exists():
            raise HTTPException(status_code=409, detail="Download the verified PDF before running OCR")
        storage_dir = settings.knowledge_storage_dir.resolve()
        output_path = storage_dir / f"{source.id}.ocr.pdf"
        temporary_path = storage_dir / f"{source.id}.ocr.pdf.part"

    temporary_path.unlink(missing_ok=True)
    try:
        completed = subprocess.run(
            [
                "ocrmypdf", "--force-ocr", "--deskew", "--rotate-pages", "--output-type", "pdfa",
                # The review derivative is private and the original remains
                # untouched. PDF/A plus OCRmyPDF's strongest supported
                # optimizer prevents long, high-resolution archive scans from
                # expanding beyond the private-storage cap while keeping pages
                # legible for page comparison and text extraction.
                "--optimize", "3", "--jpeg-quality", "55", "--png-quality", "55",
                "--max-image-mpixels", OCR_MAX_IMAGE_MPIXELS, "--language", "eng",
                str(original_path), str(temporary_path),
            ],
            capture_output=True,
            text=True,
            timeout=settings.knowledge_ocr_timeout_seconds,
            check=False,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail="English OCR is not installed in the API container") from exc
    except subprocess.TimeoutExpired as exc:
        temporary_path.unlink(missing_ok=True)
        raise HTTPException(status_code=504, detail="English OCR timed out; the original PDF remains unchanged") from exc

    if completed.returncode != 0 or not temporary_path.exists():
        # Keep the browser response generic, but retain OCRmyPDF's diagnostic in
        # the private API logs. This makes a failed long-running job actionable
        # without disclosing document details to a visitor-facing surface.
        diagnostic = (completed.stderr or completed.stdout or "no diagnostic output").strip()
        logger.warning(
            "Private English OCR produced no usable PDF for source %s (exit %s): %s",
            source_id,
            completed.returncode,
            diagnostic[-4_000:],
        )
        temporary_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="English OCR could not produce a readable private PDF")
    if temporary_path.stat().st_size > settings.knowledge_max_ocr_bytes:
        temporary_path.unlink(missing_ok=True)
        raise HTTPException(status_code=413, detail="OCR output exceeds the configured private storage limit")
    try:
        with temporary_path.open("rb") as handle:
            if handle.read(5) != b"%PDF-":
                raise ValueError("missing PDF signature")
        ocr_page_count = len(PdfReader(str(temporary_path)).pages)
    except Exception as exc:
        temporary_path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="English OCR output could not be validated") from exc

    temporary_path.replace(output_path)
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        assert source is not None
        db.execute(delete(KnowledgeSourceChunk).where(KnowledgeSourceChunk.source_id == source_id))
        source.ocr_storage_key = output_path.name
        source.ocr_sha256 = _file_sha256(output_path)
        source.ocr_page_count = ocr_page_count
        source.text_quality_status = "ocr_generated"
        source.status = "ocr_ready"
        source.review_notes = "English OCR PDF generated privately. Extract its text next; no source content is live."
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        return _serialize_source(source)


def run_english_ocr_job(source_id: str, settings: Settings) -> None:
    """Run after the admin request returns, so a long scan does not time out."""
    try:
        run_english_ocr(source_id, settings)
    except HTTPException as exc:
        logger.warning("Private English OCR failed for source %s: %s", source_id, exc.detail)
        failure_note = str(exc.detail)
        with SessionLocal() as db:
            source = db.get(KnowledgeSource, source_id)
            if source is not None and source.status == "ocr_processing":
                source.status = "needs_ocr"
                source.text_quality_status = "needs_ocr"
                source.review_notes = f"English OCR did not finish: {failure_note}. The original PDF is unchanged; check API logs and retry."
                source.updated_at = _now()
                db.commit()
    except Exception:
        logger.exception("Private English OCR crashed for source %s", source_id)
        with SessionLocal() as db:
            source = db.get(KnowledgeSource, source_id)
            if source is not None and source.status == "ocr_processing":
                source.status = "needs_ocr"
                source.text_quality_status = "needs_ocr"
                source.review_notes = (
                    "English OCR did not finish. The original PDF is unchanged; "
                    "check API logs and retry the private OCR job."
                )
                source.updated_at = _now()
                db.commit()


def extract_source(source_id: str, settings: Settings) -> dict:
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        native_text_url = _native_page_text_url(source)
        permitted_statuses = {"downloaded", "needs_ocr", "ocr_ready"}
        if native_text_url:
            # A verified native text layer may replace only unreviewed drafts.
            # Once anything has been approved, a new source revision is needed.
            permitted_statuses.add("review")
        if source.status not in permitted_statuses:
            raise HTTPException(status_code=409, detail="Download the approved PDF before extracting it")
        original_path = _document_path(source, settings)
        if not original_path.exists():
            raise HTTPException(status_code=409, detail="Knowledge PDF is not available in private storage")
        reviewed = db.scalar(select(KnowledgeSourceChunk.id).where(
            KnowledgeSourceChunk.source_id == source_id,
            KnowledgeSourceChunk.status.in_(("approved", "indexed")),
        ))
        if reviewed:
            raise HTTPException(status_code=409, detail="Approved chunks cannot be replaced; register a new source revision instead")
        path = _ocr_document_path(source, settings) or original_path
        prior_ocr_path = _ocr_document_path(source, settings) if native_text_url else None
        extraction_method = "Verified Archive native text" if native_text_url else ("OCR" if source.ocr_storage_key else "Native PDF")

    try:
        if native_text_url:
            raw_pages = _fetch_native_page_text(native_text_url)
        else:
            reader = PdfReader(str(path))
            raw_pages = [(index + 1, page.extract_text() or "") for index, page in enumerate(reader.pages)]
    except Exception as exc:  # pypdf uses several parser-specific exception classes.
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=422, detail="PDF text extraction failed; manual OCR is required") from exc

    pages = [(page_number, clean_ocr_text(text)) for page_number, text in raw_pages]
    quality = assess_text_quality(pages)
    if not quality["passed"]:
        with SessionLocal() as db:
            source = db.get(KnowledgeSource, source_id)
            assert source is not None
            db.execute(delete(KnowledgeSourceChunk).where(KnowledgeSourceChunk.source_id == source_id))
            source.status = "needs_ocr"
            source.text_quality_status = "needs_ocr"
            source.review_notes = _quality_failure_note(quality, extraction_method)
            source.updated_at = _now()
            db.commit()
            db.refresh(source)
            return {**_serialize_source(source), "extracted_chunks": 0, "quality": quality}

    chunks: list[tuple[int, str, str]] = []
    raw_by_page = dict(raw_pages)
    for page_number, page_text in pages:
        for text in _split_page(page_text):
            # A page normally yields one chunk. Preserve the raw page text for
            # audit even if a long page was split for RAG retrieval.
            chunks.append((page_number, raw_by_page[page_number], text))
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        assert source is not None
        source.page_count = len(pages)
        if native_text_url:
            # The native layer replaces the failed private OCR derivative; the
            # verified original PDF remains in storage for page previews.
            source.ocr_storage_key = None
            source.ocr_sha256 = None
            source.ocr_page_count = None
        db.execute(delete(KnowledgeSourceChunk).where(KnowledgeSourceChunk.source_id == source_id))
        auto_rejected = 0
        for ordinal, (page_number, raw_text, text) in enumerate(chunks, start=1):
            rejection_reason = _auto_rejection_reason(source, page_number, text)
            if rejection_reason:
                auto_rejected += 1
            db.add(KnowledgeSourceChunk(
                id=str(uuid4()), source_id=source_id, ordinal=ordinal, raw_text=raw_text, text=text,
                page_start=page_number, page_end=page_number, language=source.text_language,
                status="rejected" if rejection_reason else "draft",
                quality_status="front_matter" if rejection_reason else chunk_quality_status(text),
                reviewer="automated source pre-screen" if rejection_reason else None,
                reviewed_on=_now() if rejection_reason else None,
                review_notes=rejection_reason,
            ))
        source.status = "review" if chunks else "needs_ocr"
        source.text_quality_status = "passed" if chunks else "needs_ocr"
        source.review_notes = (
            f"{extraction_method} text passed the automated quality check. "
            f"{auto_rejected} non-retrieval front-matter chunks were automatically rejected; "
            "remaining drafts require source-page comparison before approval."
            if chunks else "No substantive text was extracted. Run English OCR before review."
        )
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        result = {**_serialize_source(source), "extracted_chunks": len(chunks), "quality": quality}
    if prior_ocr_path:
        prior_ocr_path.unlink(missing_ok=True)
    return result


def prepare_clean_review(source_id: str) -> dict:
    """Prepare existing OCR drafts for editable, source-page review.

    This also upgrades drafts created before raw-text preservation existed.
    Already approved material is deliberately immutable.
    """
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        reviewed = db.scalar(select(KnowledgeSourceChunk.id).where(
            KnowledgeSourceChunk.source_id == source_id,
            KnowledgeSourceChunk.status.in_(("approved", "indexed")),
        ))
        if reviewed:
            raise HTTPException(status_code=409, detail="Approved chunks cannot be rewritten; register a new source revision instead")
        chunks = db.scalars(select(KnowledgeSourceChunk).where(
            KnowledgeSourceChunk.source_id == source_id,
        ).order_by(KnowledgeSourceChunk.ordinal)).all()
        if not chunks:
            raise HTTPException(status_code=409, detail="Extract source text before preparing clean review")

        auto_rejected = 0
        for chunk in chunks:
            raw_text = chunk.raw_text or chunk.text
            chunk.raw_text = raw_text
            chunk.text = clean_ocr_text(raw_text)
            rejection_reason = _auto_rejection_reason(source, chunk.page_start, chunk.text)
            if rejection_reason:
                chunk.status = "rejected"
                chunk.quality_status = "front_matter"
                chunk.reviewer = "automated source pre-screen"
                chunk.reviewed_on = _now()
                chunk.review_notes = rejection_reason
                auto_rejected += 1
            elif chunk.status == "draft":
                chunk.quality_status = chunk_quality_status(chunk.text)
            chunk.updated_at = _now()

        source.status = "review"
        source.text_quality_status = "clean_review_ready"
        source.review_notes = (
            f"Clean review preparation finished. {auto_rejected} front-matter chunks were automatically rejected. "
            "Each remaining draft has its raw OCR, cleaned text, and original page preview available privately."
        )
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        return _serialize_source(source)


def begin_automatic_clean_review_and_index(source_id: str, reviewer: str) -> dict:
    """Approve only clean, substantive OCR pages and reserve them for indexing.

    The action is intentionally one-way for this source revision: it never
    edits raw OCR, never tries to guess scan errors, and leaves every uncertain
    page as a private draft.  Publishing is delegated to the background index
    job so a large historic book does not keep the admin browser request open.
    """
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        if source.status == "indexing":
            raise HTTPException(status_code=409, detail="Automatic indexing is already running for this source")
        if source.status == "indexed":
            raise HTTPException(status_code=409, detail="This source revision has already been indexed")
        if source.text_quality_status not in {"clean_review_ready", "passed"}:
            raise HTTPException(status_code=409, detail="Prepare clean review before automatic approval")

        chunks = db.scalars(select(KnowledgeSourceChunk).where(
            KnowledgeSourceChunk.source_id == source_id,
            KnowledgeSourceChunk.status == "draft",
        ).order_by(KnowledgeSourceChunk.ordinal)).all()
        approved = 0
        held = 0
        chapter: str | None = None
        for chunk in chunks:
            heading = _chapter_heading_for_source(source, chunk.text)
            if heading:
                chapter = heading
            hold_reason = _automatic_approval_hold_reason(chunk)
            if hold_reason:
                held += 1
                chunk.review_notes = f"Automated hold: {hold_reason}. This page was not indexed."
                chunk.updated_at = _now()
                continue
            chunk.status = "approved"
            chunk.chapter = chapter
            chunk.topic = ", ".join(infer_topics(chunk.text)) or "classical_astrology"
            chunk.reviewer = reviewer
            chunk.reviewed_on = _now()
            chunk.review_notes = (
                "Automated clean-OCR approval: substantive English text passed the "
                "mechanical quality and non-retrieval checks. Raw OCR remains private."
            )
            chunk.updated_at = _now()
            approved += 1

        if not approved:
            db.commit()
            raise HTTPException(status_code=422, detail="No page met the conservative automatic-approval checks; nothing was indexed")
        source.status = "indexing"
        source.text_quality_status = "automatic_indexing"
        source.reviewer = reviewer
        source.reviewed_on = _now()
        source.review_notes = (
            f"Automatic clean review approved {approved} high-confidence chapter pages; "
            f"{held} uncertain pages remain private and are excluded. Indexing runs in the background."
        )
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        return {**_serialize_source(source), "automatic_approved": approved, "automatic_held": held}


async def run_automatic_index_job(source_id: str, settings: Settings, reviewer: str) -> None:
    """Finish the private background index and leave failures retryable."""
    try:
        await index_approved_chunks(source_id, settings, reviewer)
    except HTTPException as exc:
        logger.warning("Automatic indexing failed for source %s: %s", source_id, exc.detail)
        failure_note = str(exc.detail)
    except Exception:
        logger.exception("Automatic indexing crashed for source %s", source_id)
        failure_note = "The private index job failed unexpectedly; approved pages remain private and retryable."
    else:
        return

    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is not None and source.status == "indexing":
            source.status = "review"
            source.text_quality_status = "automatic_index_failed"
            source.review_notes = f"Automatic indexing did not finish: {failure_note}"
            source.updated_at = _now()
            db.commit()


def review_chunk(source_id: str, chunk_id: str, payload: dict) -> dict:
    with SessionLocal() as db:
        chunk = db.get(KnowledgeSourceChunk, chunk_id)
        if chunk is None or chunk.source_id != source_id:
            raise HTTPException(status_code=404, detail="Knowledge chunk was not found")
        if chunk.quality_status == "front_matter" and payload["status"] != "rejected":
            raise HTTPException(status_code=409, detail="Auto-rejected front matter cannot be approved or indexed")
        proposed_text = payload.get("text")
        if proposed_text is not None:
            chunk.raw_text = chunk.raw_text or chunk.text
            chunk.text = clean_ocr_text(proposed_text)
            chunk.quality_status = chunk_quality_status(chunk.text)
        if payload["status"] == "approved" and chunk.quality_status != "passed":
            raise HTTPException(status_code=422, detail="Correct the text-quality flags before approving this source page")
        chunk.status = payload["status"]
        chunk.reviewer = payload["reviewer"]
        chunk.reviewed_on = _now()
        chunk.chapter = payload.get("chapter") or None
        chunk.topic = payload.get("topic") or None
        if payload.get("notes") is not None:
            chunk.review_notes = payload["notes"] or None
        chunk.updated_at = _now()
        db.commit()
        db.refresh(chunk)
        return _serialize_chunk(chunk)


async def index_approved_chunks(source_id: str, settings: Settings, reviewer: str) -> dict:
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        chunks = db.scalars(select(KnowledgeSourceChunk).where(
            KnowledgeSourceChunk.source_id == source_id,
            KnowledgeSourceChunk.status == "approved",
        ).order_by(KnowledgeSourceChunk.ordinal)).all()
        if not chunks:
            raise HTTPException(status_code=409, detail="Approve at least one reviewed chunk before indexing")
        source_data = _serialize_source(source)
        chunk_data = [_serialize_chunk(chunk) for chunk in chunks]

    indexed: list[tuple[str, str]] = []
    review_day = _now().date().isoformat()
    for chunk in chunk_data:
        citation = {
            "metadata_version": "veda-citation-v1",
            "source_type": source_data["source_type"],
            "license_status": source_data["license_status"],
            "work_title": source_data["work_title"],
            "author_or_editor": source_data["author_or_editor"],
            "edition": source_data["edition"],
            "translator": source_data["translator"],
            "publication_year": source_data["publication_year"],
            "chapter": chunk["chapter"],
            "page_start": chunk["page_start"],
            "page_end": chunk["page_end"],
            "source_url": source_data["source_url"],
            "license_reference": source_data["license_reference"],
            "reviewer": chunk["reviewer"] or reviewer,
            "reviewed_on": (chunk["reviewed_on"] or review_day)[:10],
            "approval_status": "approved",
        }
        point_id = await ingest_chunk(
            chunk["text"], source_data["work_title"], chunk["chapter"], settings,
            topic=chunk["topic"], language=source_data["text_language"],
            source_url=source_data["source_url"], editorial_status="approved", citation=citation,
            record_key=f"source:{source_id}:chunk:{chunk['ordinal']}",
        )
        indexed.append((chunk["id"], point_id))

    with SessionLocal() as db:
        for chunk_id, point_id in indexed:
            chunk = db.get(KnowledgeSourceChunk, chunk_id)
            assert chunk is not None
            chunk.status = "indexed"
            chunk.qdrant_point_id = point_id
            chunk.updated_at = _now()
        source = db.get(KnowledgeSource, source_id)
        assert source is not None
        source.status = "indexed"
        source.reviewer = reviewer
        source.reviewed_on = _now()
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        return {**_serialize_source(source), "indexed_chunks": len(indexed)}
