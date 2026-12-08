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
from urllib.parse import urlparse
from uuid import uuid4
import re

import httpx
from fastapi import HTTPException
from pypdf import PdfReader
from sqlalchemy import delete, select

from .config import Settings
from .database import SessionLocal
from .models import KnowledgeSource, KnowledgeSourceChunk
from .rag import ingest_chunk


APPROVED_DOWNLOAD_HOSTS = frozenset({"archive.org", "www.archive.org", "commons.wikimedia.org", "upload.wikimedia.org"})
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
        "id": chunk.id, "ordinal": chunk.ordinal, "text": chunk.text,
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


def register_source(payload: dict) -> dict:
    _validate_source_urls(payload["source_url"], payload["download_url"])
    with SessionLocal() as db:
        existing = db.scalar(select(KnowledgeSource).where(KnowledgeSource.slug == payload["slug"]))
        if existing:
            return _serialize_source(existing)
        source = KnowledgeSource(id=str(uuid4()), status="registered", **payload)
        db.add(source)
        db.commit()
        db.refresh(source)
        return _serialize_source(source)


def register_brihat_jataka() -> dict:
    return register_source(BRIHAT_JATAKA_SOURCE)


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


def _document_path(source: KnowledgeSource, settings: Settings) -> Path:
    filename = source.storage_key or f"{source.id}.pdf"
    storage_dir = settings.knowledge_storage_dir.resolve()
    path = (storage_dir / filename).resolve()
    if storage_dir not in path.parents:
        raise HTTPException(status_code=500, detail="Invalid knowledge storage path")
    return path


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
        source.storage_key = path.name
        source.sha256 = digest.hexdigest()
        source.file_size_bytes = written
        source.page_count = page_count
        source.status = "downloaded"
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        return _serialize_source(source)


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


def extract_source(source_id: str, settings: Settings) -> dict:
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        if source is None:
            raise HTTPException(status_code=404, detail="Knowledge source was not found")
        if source.status not in {"downloaded", "needs_ocr", "review"}:
            raise HTTPException(status_code=409, detail="Download the approved PDF before extracting it")
        path = _document_path(source, settings)
        if not path.exists():
            raise HTTPException(status_code=409, detail="Knowledge PDF is not available in private storage")

    try:
        reader = PdfReader(str(path))
        pages = [(index + 1, page.extract_text() or "") for index, page in enumerate(reader.pages)]
    except Exception as exc:  # pypdf uses several parser-specific exception classes.
        raise HTTPException(status_code=422, detail="PDF text extraction failed; manual OCR is required") from exc

    chunks: list[tuple[int, str]] = []
    for page_number, page_text in pages:
        chunks.extend((page_number, text) for text in _split_page(page_text))
    with SessionLocal() as db:
        source = db.get(KnowledgeSource, source_id)
        assert source is not None
        source.page_count = len(pages)
        db.execute(delete(KnowledgeSourceChunk).where(KnowledgeSourceChunk.source_id == source_id))
        for ordinal, (page_number, text) in enumerate(chunks, start=1):
            db.add(KnowledgeSourceChunk(
                id=str(uuid4()), source_id=source_id, ordinal=ordinal, text=text,
                page_start=page_number, page_end=page_number, language=source.text_language,
                status="draft",
            ))
        source.status = "review" if chunks else "needs_ocr"
        source.updated_at = _now()
        db.commit()
        db.refresh(source)
        return {**_serialize_source(source), "extracted_chunks": len(chunks)}


def review_chunk(source_id: str, chunk_id: str, payload: dict) -> dict:
    with SessionLocal() as db:
        chunk = db.get(KnowledgeSourceChunk, chunk_id)
        if chunk is None or chunk.source_id != source_id:
            raise HTTPException(status_code=404, detail="Knowledge chunk was not found")
        chunk.status = payload["status"]
        chunk.reviewer = payload["reviewer"]
        chunk.reviewed_on = _now()
        chunk.chapter = payload.get("chapter") or None
        chunk.topic = payload.get("topic") or None
        chunk.review_notes = payload.get("notes") or None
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
