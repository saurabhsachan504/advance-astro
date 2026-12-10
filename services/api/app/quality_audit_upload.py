"""Private storage for the operator's 500-question chat-quality audit PDF.

This is deliberately separate from the knowledge library: the bank is only an
evaluation fixture.  It is never chunked, embedded, cited, or made available
to visitor chat.
"""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException

from .config import Settings
from .quality_eval import load_question_bank_pdf


QUESTION_BANK_FILENAME = "question-bank-500.pdf"
# The supplied 500-question bank is small.  Keep this limit modest because an
# operator upload should never compete with private source-PDF/OCR storage.
MAX_QUESTION_BANK_BYTES = 8 * 1024 * 1024


def private_audit_directory(settings: Settings) -> Path:
    """Return the contained, non-public directory reserved for audit fixtures."""
    knowledge_root = settings.knowledge_storage_dir.resolve()
    audit_root = (knowledge_root / "private-evals").resolve()
    if audit_root.parent != knowledge_root:
        raise HTTPException(status_code=500, detail="Invalid private audit storage path")
    audit_root.mkdir(parents=True, exist_ok=True)
    return audit_root


async def read_question_bank_upload(upload: object) -> bytes:
    """Read one small PDF upload while enforcing the server-side byte limit."""
    filename = str(getattr(upload, "filename", "") or "")
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=422, detail="Upload the 500-question bank as a PDF file")

    content = bytearray()
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        content.extend(chunk)
        if len(content) > MAX_QUESTION_BANK_BYTES:
            raise HTTPException(status_code=413, detail="The private question-bank PDF must be 8 MB or smaller")

    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="The uploaded file is not a readable PDF")
    return bytes(content)


def store_question_bank_pdf(content: bytes, settings: Settings) -> dict[str, int | str]:
    """Validate and atomically replace the current private 500-question bank."""
    if len(content) > MAX_QUESTION_BANK_BYTES:
        raise HTTPException(status_code=413, detail="The private question-bank PDF must be 8 MB or smaller")
    if not content.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="The uploaded file is not a readable PDF")

    audit_root = private_audit_directory(settings)
    destination = audit_root / QUESTION_BANK_FILENAME
    temporary = audit_root / f".{QUESTION_BANK_FILENAME}.{uuid4().hex}.uploading"
    try:
        temporary.write_bytes(content)
        cases = load_question_bank_pdf(temporary)
        temporary.replace(destination)
    except HTTPException:
        temporary.unlink(missing_ok=True)
        raise
    except ValueError as exc:
        temporary.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OSError as exc:
        temporary.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="The private question-bank PDF could not be saved") from exc

    return {
        "file_name": QUESTION_BANK_FILENAME,
        "question_count": len(cases),
        "bytes": len(content),
        "message": "The 500-question PDF is stored privately for quality audits only. It was not added to RAG.",
    }
