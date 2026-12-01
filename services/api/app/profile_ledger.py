"""Minimal, chart-bound evidence ledger for consistent profile conversations."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from .database import SessionLocal
from .models import ProfileEvidenceLedger
from .schemas import AstroChatRequest


def chart_fingerprint(request: AstroChatRequest) -> str:
    """Return a stable hash for calculated chart inputs, excluding the person's name."""
    payload = {
        "birth_datetime": request.birth_datetime.isoformat(),
        "timezone": request.timezone,
        "latitude": request.latitude,
        "longitude": request.longitude,
        "ayanamsa": request.ayanamsa,
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def load_evidence(profile_reference: str | None, fingerprint: str) -> list[dict[str, Any]]:
    """Load only the latest domain evidence for this exact chart; fail open for chat."""
    if not profile_reference:
        return []
    try:
        with SessionLocal() as db:
            rows = db.scalars(
                select(ProfileEvidenceLedger)
                .where(
                    ProfileEvidenceLedger.profile_reference == profile_reference,
                    ProfileEvidenceLedger.chart_fingerprint == fingerprint,
                )
                .order_by(ProfileEvidenceLedger.updated_at.desc())
            ).all()
            return [dict(row.evidence) for row in rows]
    except SQLAlchemyError:
        return []


def save_evidence(profile_reference: str | None, fingerprint: str, domain: str | None, evidence: dict[str, Any]) -> None:
    """Upsert minimal deterministic evidence; never persist question text or an LLM answer."""
    if not profile_reference or not domain:
        return
    try:
        with SessionLocal() as db:
            row = db.scalar(
                select(ProfileEvidenceLedger).where(
                    ProfileEvidenceLedger.profile_reference == profile_reference,
                    ProfileEvidenceLedger.chart_fingerprint == fingerprint,
                    ProfileEvidenceLedger.domain == domain,
                )
            )
            if row is None:
                row = ProfileEvidenceLedger(
                    id=str(uuid4()),
                    profile_reference=profile_reference,
                    chart_fingerprint=fingerprint,
                    domain=domain,
                    evidence=evidence,
                )
                db.add(row)
            else:
                row.evidence = evidence
                row.updated_at = datetime.utcnow()
            db.commit()
    except SQLAlchemyError:
        # A reading must remain available when optional persistence is absent.
        return


def evidence_by_domain(entries: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Build a validated domain index from previously stored minimal evidence."""
    # ``load_evidence`` returns newest entries first. Preserve that order so a
    # future storage migration that permits historic versions cannot allow an
    # older record to overwrite the latest one in this convenient index.
    indexed: dict[str, dict[str, Any]] = {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("domain"), str):
            continue
        indexed.setdefault(str(entry["domain"]), entry)
    return indexed
