import asyncio

import pytest

from app.knowledge_citations import (
    CITATION_METADATA_VERSION,
    citation_validation_errors,
    normalize_citation_metadata,
    require_publishable_citation,
)
from app.knowledge_seed import APPROVED_STARTER_KNOWLEDGE
from app.rag import ingest_chunk
from app.schemas import KnowledgeChunkCreate
from app.config import Settings


def test_every_approved_starter_pack_has_complete_first_party_citation_metadata():
    assert len(APPROVED_STARTER_KNOWLEDGE) == 85
    for record in APPROVED_STARTER_KNOWLEDGE:
        citation = record["citation"]
        assert citation["metadata_version"] == CITATION_METADATA_VERSION
        assert citation["source_type"] == "original_editorial"
        assert citation["license_status"] == "original"
        assert citation["work_title"] == record["source"]
        assert citation["chapter"] == record["section"]
        assert citation_validation_errors(citation) == []


def test_missing_citation_on_existing_admin_ingestion_defaults_to_reviewed_original_editorial():
    request = KnowledgeChunkCreate(text="x" * 30, source="VEDA Astro editorial note", section="Example")

    citation = normalize_citation_metadata(
        request.citation.model_dump(mode="json") if request.citation else None,
        source=request.source,
        section=request.section,
        source_url=request.source_url,
        editorial_status=request.editorial_status,
    )

    assert citation["source_type"] == "original_editorial"
    assert citation["approval_status"] == "approved"
    assert citation_validation_errors(citation) == []


def test_approved_external_knowledge_needs_license_review_and_locator():
    incomplete = normalize_citation_metadata(
        {
            "source_type": "licensed",
            "license_status": "licensed",
            "work_title": "Example licensed title",
            "approval_status": "approved",
        },
        source="Example publisher",
        editorial_status="approved",
    )

    errors = citation_validation_errors(incomplete)

    assert "approved external knowledge requires author_or_editor" in errors
    assert "approved external knowledge requires edition" in errors
    assert "approved external knowledge requires source_url" in errors
    assert "approved external knowledge requires license_reference" in errors
    assert "approved external knowledge requires chapter or page_start" in errors
    assert "approved knowledge requires reviewer and reviewed_on" in errors
    with pytest.raises(ValueError, match="Invalid approved knowledge citation"):
        require_publishable_citation(incomplete)

    # The protected ingestion path repeats the policy check before calling an
    # embedding provider or Qdrant, so an API caller cannot bypass it.
    with pytest.raises(ValueError, match="Invalid approved knowledge citation"):
        asyncio.run(
            ingest_chunk(
                "x" * 30,
                "Example publisher",
                "Example section",
                Settings(),
                citation=incomplete,
            )
        )


def test_reviewed_public_domain_chunk_has_complete_machine_readable_provenance():
    citation = normalize_citation_metadata(
        {
            "source_type": "public_domain",
            "license_status": "public_domain_verified",
            "work_title": "Example public-domain work",
            "author_or_editor": "Example author",
            "edition": "Digitised edition",
            "translator": "Example translator",
            "publication_year": 1900,
            "chapter": "Chapter 2",
            "page_start": 14,
            "page_end": 16,
            "source_url": "https://example.org/work",
            "license_reference": "Verified public-domain record",
            "reviewer": "Editorial reviewer",
            "reviewed_on": "2026-12-03",
            "approval_status": "approved",
        },
        source="Example archive",
        editorial_status="approved",
    )

    require_publishable_citation(citation)
    assert citation["page_start"] == 14
    assert citation["page_end"] == 16
    assert citation["translator"] == "Example translator"


def test_chunk_schema_accepts_a_draft_citation_for_human_review_before_approval():
    request = KnowledgeChunkCreate(
        text="x" * 30,
        source="Example archive",
        editorial_status="draft",
        citation={
            "source_type": "public_domain",
            "license_status": "public_domain_verified",
            "work_title": "Example public-domain work",
        },
    )

    assert request.citation is not None
    assert request.citation.approval_status == "draft"
