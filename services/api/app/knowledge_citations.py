"""Citation metadata policy for approved RAG knowledge.

The application currently ships only project-authored editorial packs.  This
module gives those packs complete provenance now and establishes the stricter
requirements that a future public-domain or licensed book/PDF chunk must meet
before it can become retrievable in a visitor answer.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


CITATION_METADATA_VERSION = "veda-citation-v1"
EDITORIAL_REVIEW_DATE = "2026-12-03"
SOURCE_TYPES = frozenset({"original_editorial", "public_domain", "licensed", "permission_granted"})
LICENSE_STATUSES = frozenset({"original", "public_domain_verified", "licensed", "permission_granted", "unknown"})
_LICENSES_BY_SOURCE_TYPE = {
    "original_editorial": {"original"},
    "public_domain": {"public_domain_verified"},
    "licensed": {"licensed"},
    "permission_granted": {"permission_granted"},
}


def original_editorial_citation(*, source: str, section: str | None = None) -> dict[str, Any]:
    """Return the approved provenance used by VEDA's own editorial packs."""
    return {
        "metadata_version": CITATION_METADATA_VERSION,
        "source_type": "original_editorial",
        "license_status": "original",
        "work_title": source,
        "author_or_editor": "VEDA Astro Editorial Team",
        "edition": "Editorial release 2026",
        "translator": None,
        "publication_year": 2026,
        "chapter": section or None,
        "page_start": None,
        "page_end": None,
        "source_url": None,
        "license_reference": "Original VEDA Astro editorial content",
        "reviewer": "VEDA Astro Editorial Review",
        "reviewed_on": EDITORIAL_REVIEW_DATE,
        "approval_status": "approved",
    }


def normalize_citation_metadata(
    citation: Mapping[str, Any] | None,
    *,
    source: str,
    section: str | None = None,
    source_url: str | None = None,
    editorial_status: str = "approved",
) -> dict[str, Any]:
    """Create a stable, JSON-safe citation payload without inventing facts.

    No citation supplied means first-party original editorial content.  This
    keeps the existing protected endpoint backward compatible while external
    material still has to declare its source type explicitly.
    """
    normalized = original_editorial_citation(source=source, section=section) if citation is None else {
        "metadata_version": str(citation.get("metadata_version") or CITATION_METADATA_VERSION),
        "source_type": str(citation.get("source_type") or ""),
        "license_status": str(citation.get("license_status") or "unknown"),
        "work_title": str(citation.get("work_title") or ""),
        "author_or_editor": _optional_text(citation.get("author_or_editor")),
        "edition": _optional_text(citation.get("edition")),
        "translator": _optional_text(citation.get("translator")),
        "publication_year": citation.get("publication_year"),
        "chapter": _optional_text(citation.get("chapter")),
        "page_start": citation.get("page_start"),
        "page_end": citation.get("page_end"),
        "source_url": _optional_text(citation.get("source_url")),
        "license_reference": _optional_text(citation.get("license_reference")),
        "reviewer": _optional_text(citation.get("reviewer")),
        "reviewed_on": _optional_text(citation.get("reviewed_on")),
        "approval_status": str(citation.get("approval_status") or editorial_status),
    }
    # ``source_url`` existed before the citation object. Preserve it as a
    # compatibility alias, but keep one canonical value in the citation.
    if source_url and not normalized.get("source_url"):
        normalized["source_url"] = source_url
    normalized["approval_status"] = editorial_status
    return normalized


def citation_validation_errors(
    citation: Mapping[str, Any], *, require_approved: bool = True) -> list[str]:
    """Return concrete policy errors; callers decide how to expose them."""
    errors: list[str] = []
    source_type = str(citation.get("source_type") or "")
    license_status = str(citation.get("license_status") or "")
    if str(citation.get("metadata_version") or "") != CITATION_METADATA_VERSION:
        errors.append("unsupported citation metadata version")
    if source_type not in SOURCE_TYPES:
        errors.append("source_type must identify original, public-domain, licensed, or permitted material")
    if license_status not in LICENSE_STATUSES:
        errors.append("license_status is invalid")
    elif source_type in _LICENSES_BY_SOURCE_TYPE and license_status not in _LICENSES_BY_SOURCE_TYPE[source_type]:
        errors.append("license_status does not match source_type")
    if not str(citation.get("work_title") or "").strip():
        errors.append("work_title is required")
    page_start, page_end = citation.get("page_start"), citation.get("page_end")
    if page_start is not None and (not isinstance(page_start, int) or page_start < 1):
        errors.append("page_start must be a positive integer")
    if page_end is not None and (not isinstance(page_end, int) or page_end < 1):
        errors.append("page_end must be a positive integer")
    if isinstance(page_start, int) and isinstance(page_end, int) and page_end < page_start:
        errors.append("page_end cannot precede page_start")
    if not require_approved:
        return errors

    if str(citation.get("approval_status") or "") != "approved":
        errors.append("approved knowledge requires citation approval_status=approved")
    if not str(citation.get("reviewer") or "").strip() or not str(citation.get("reviewed_on") or "").strip():
        errors.append("approved knowledge requires reviewer and reviewed_on")
    if source_type != "original_editorial":
        for field in ("author_or_editor", "edition", "source_url", "license_reference"):
            if not str(citation.get(field) or "").strip():
                errors.append(f"approved external knowledge requires {field}")
        if not str(citation.get("chapter") or "").strip() and page_start is None:
            errors.append("approved external knowledge requires chapter or page_start")
    return errors


def require_publishable_citation(citation: Mapping[str, Any]) -> None:
    """Reject incomplete provenance before it can enter the approved corpus."""
    errors = citation_validation_errors(citation, require_approved=True)
    if errors:
        raise ValueError("Invalid approved knowledge citation: " + "; ".join(errors))


def _optional_text(value: Any) -> str | None:
    text = str(value).strip() if value is not None else ""
    return text or None
