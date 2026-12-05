"""Encrypted, account-scoped storage for birth profiles.

The database never receives readable names, birth date/times, locations, or
coordinates.  Only the profile and account identifiers remain queryable so the
application can enforce ownership before decrypting a profile.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any
from uuid import uuid4

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy import delete, select

from .config import Settings
from .database import SessionLocal
from .models import AccountProfile, ForecastObservation, ProfileEvidenceLedger
from .schemas import AccountProfileImportItem, AccountProfileInput


def _cipher(settings: Settings) -> Fernet:
    key = settings.field_encryption_key
    if not key:
        raise HTTPException(status_code=503, detail="Secure profile storage is not configured yet")
    try:
        return Fernet(key.encode("utf-8"))
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="Secure profile storage is not configured correctly") from exc


def _payload_from_input(profile: AccountProfileInput | AccountProfileImportItem) -> dict[str, Any]:
    payload = profile.model_dump(mode="json", exclude={"client_profile_id"}, exclude_none=True)
    payload["name"] = payload["name"].strip()
    payload["relationship"] = payload["relationship"].strip()
    if not payload["name"] or not payload["relationship"]:
        raise HTTPException(status_code=422, detail="Profile name and relationship are required")
    return payload


def _encrypt(payload: dict[str, Any], settings: Settings) -> str:
    plaintext = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return _cipher(settings).encrypt(plaintext).decode("ascii")


def _decode(row: AccountProfile, settings: Settings) -> dict[str, Any]:
    try:
        payload = json.loads(_cipher(settings).decrypt(row.encrypted_payload.encode("ascii")))
    except (InvalidToken, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="A saved profile could not be read securely") from exc
    if not isinstance(payload, dict):
        raise HTTPException(status_code=500, detail="A saved profile has an invalid secure payload")
    return {
        "id": row.id,
        **payload,
        "created_at": row.created_at.isoformat(),
        "updated_at": row.updated_at.isoformat(),
    }


def list_profiles(user_id: str, settings: Settings) -> list[dict[str, Any]]:
    with SessionLocal() as db:
        rows = db.scalars(
            select(AccountProfile)
            .where(AccountProfile.user_id == user_id)
            .order_by(AccountProfile.updated_at.desc())
        ).all()
        return [_decode(row, settings) for row in rows]


def create_profile(user_id: str, profile: AccountProfileInput, settings: Settings) -> dict[str, Any]:
    with SessionLocal() as db:
        row = AccountProfile(
            id=str(uuid4()),
            user_id=user_id,
            encrypted_payload=_encrypt(_payload_from_input(profile), settings),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return _decode(row, settings)


def update_profile(user_id: str, profile_id: str, profile: AccountProfileInput, settings: Settings) -> dict[str, Any]:
    with SessionLocal() as db:
        row = db.scalar(
            select(AccountProfile).where(AccountProfile.id == profile_id, AccountProfile.user_id == user_id)
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Profile not found")
        row.encrypted_payload = _encrypt(_payload_from_input(profile), settings)
        row.updated_at = datetime.utcnow()
        db.commit()
        db.refresh(row)
        return _decode(row, settings)


def import_profiles(user_id: str, profiles: list[AccountProfileImportItem], settings: Settings) -> list[dict[str, Any]]:
    """Explicit, idempotent migration for profiles the visitor already owns locally."""
    with SessionLocal() as db:
        imported: list[AccountProfile] = []
        for profile in profiles:
            row = db.scalar(
                select(AccountProfile).where(
                    AccountProfile.user_id == user_id,
                    AccountProfile.client_profile_id == profile.client_profile_id,
                )
            )
            if row is None:
                row = AccountProfile(
                    id=str(uuid4()),
                    user_id=user_id,
                    client_profile_id=profile.client_profile_id,
                    encrypted_payload=_encrypt(_payload_from_input(profile), settings),
                )
                db.add(row)
            else:
                row.encrypted_payload = _encrypt(_payload_from_input(profile), settings)
                row.updated_at = datetime.utcnow()
            imported.append(row)
        db.commit()
        for row in imported:
            db.refresh(row)
        return [_decode(row, settings) for row in imported]


def delete_profile(user_id: str, profile_id: str) -> None:
    with SessionLocal() as db:
        row = db.scalar(
            select(AccountProfile).where(AccountProfile.id == profile_id, AccountProfile.user_id == user_id)
        )
        if row is None:
            raise HTTPException(status_code=404, detail="Profile not found")
        # Associated minimal evidence and voluntary forecast records are also
        # deleted, so removing a profile has the expected privacy effect.
        db.execute(delete(ProfileEvidenceLedger).where(ProfileEvidenceLedger.profile_reference == profile_id))
        db.execute(delete(ForecastObservation).where(ForecastObservation.profile_reference == profile_id))
        db.delete(row)
        db.commit()


def ensure_profile_owner(user_id: str, profile_id: str) -> None:
    """Do not allow a caller to attach another account's profile id to chat memory."""
    with SessionLocal() as db:
        owned = db.scalar(
            select(AccountProfile.id).where(AccountProfile.id == profile_id, AccountProfile.user_id == user_id)
        )
        if owned is None:
            raise HTTPException(status_code=404, detail="Profile not found")
