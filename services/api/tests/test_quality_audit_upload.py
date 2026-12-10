from pathlib import Path

import pytest
from fastapi import HTTPException
from reportlab.pdfgen import canvas

from app.config import Settings
from app.quality_audit_upload import QUESTION_BANK_FILENAME, store_question_bank_pdf


def _question_bank_pdf(path: Path, count: int = 500) -> bytes:
    document = canvas.Canvas(str(path))
    y = 780
    for number in range(1, count + 1):
        document.drawString(48, y, f"{number}. Kya mera sawal number {number} hai?")
        y -= 14
        if y < 48:
            document.showPage()
            y = 780
    document.save()
    return path.read_bytes()


def test_question_bank_upload_stays_private_and_requires_exactly_500_questions(tmp_path):
    settings = Settings(knowledge_storage_dir=tmp_path / "knowledge")
    result = store_question_bank_pdf(_question_bank_pdf(tmp_path / "bank.pdf"), settings)

    saved = tmp_path / "knowledge" / "private-evals" / QUESTION_BANK_FILENAME
    assert saved.is_file()
    assert result["question_count"] == 500
    assert "not added to RAG" in str(result["message"])

    with pytest.raises(HTTPException) as invalid:
        store_question_bank_pdf(_question_bank_pdf(tmp_path / "partial.pdf", count=499), settings)
    assert invalid.value.status_code == 422
    assert saved.is_file()
