"""Account-owned privacy controls for export and irreversible deletion."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, select, update

from .config import Settings
from .database import SessionLocal
from .models import (
    AccountProfile,
    AccountSession,
    AccountUser,
    AdminAuditLog,
    ForecastObservation,
    ProfileEvidenceLedger,
)
from .profile_storage import _decode


def _timestamp(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def export_account_data(user_id: str, settings: Settings) -> dict[str, Any]:
    """Return only the caller's portable account data, never credentials/audits."""
    with SessionLocal() as db:
        user = db.get(AccountUser, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Account was not found")

        rows = db.scalars(
            select(AccountProfile)
            .where(AccountProfile.user_id == user_id)
            .order_by(AccountProfile.created_at.asc())
        ).all()
        profiles = [_decode(row, settings) for row in rows]
        profile_ids = [row.id for row in rows]

        forecasts: list[dict[str, Any]] = []
        evidence: list[dict[str, Any]] = []
        if profile_ids:
            forecasts = [
                {
                    "id": row.id,
                    "profile_reference": row.profile_reference,
                    "prediction": row.prediction,
                    "rule_key": row.rule_key,
                    "due_at": _timestamp(row.due_at),
                    "status": row.status,
                    "outcome": row.outcome,
                    "created_at": _timestamp(row.created_at),
                    "feedback_at": _timestamp(row.feedback_at),
                }
                for row in db.scalars(
                    select(ForecastObservation)
                    .where(ForecastObservation.profile_reference.in_(profile_ids))
                    .order_by(ForecastObservation.created_at.asc())
                ).all()
            ]
            evidence = [
                {
                    "id": row.id,
                    "profile_reference": row.profile_reference,
                    "chart_fingerprint": row.chart_fingerprint,
                    "domain": row.domain,
                    "evidence": row.evidence,
                    "created_at": _timestamp(row.created_at),
                    "updated_at": _timestamp(row.updated_at),
                }
                for row in db.scalars(
                    select(ProfileEvidenceLedger)
                    .where(ProfileEvidenceLedger.profile_reference.in_(profile_ids))
                    .order_by(ProfileEvidenceLedger.created_at.asc())
                ).all()
            ]

        return {
            "export_version": "1.0",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "account": {
                "id": user.id,
                "email": user.email,
                "display_name": user.display_name,
                "provider": "google",
                "created_at": _timestamp(user.created_at),
                "updated_at": _timestamp(user.updated_at),
            },
            "profiles": profiles,
            "forecast_feedback": forecasts,
            "calculated_evidence": evidence,
            "excluded": [
                "Google subject identifier",
                "session credentials and token digests",
                "encrypted database payloads",
                "internal admin audit records",
            ],
        }


def delete_account_data(user_id: str, confirmed_email: str) -> None:
    """Permanently erase an account and its account-owned data in one transaction."""
    with SessionLocal() as db:
        user = db.get(AccountUser, user_id)
        if user is None:
            raise HTTPException(status_code=404, detail="Account was not found")
        if user.email.casefold() != confirmed_email.strip().casefold():
            raise HTTPException(status_code=403, detail="Enter the signed-in email exactly to delete this account")

        profile_ids = list(
            db.scalars(select(AccountProfile.id).where(AccountProfile.user_id == user_id)).all()
        )
        if profile_ids:
            db.execute(delete(ProfileEvidenceLedger).where(ProfileEvidenceLedger.profile_reference.in_(profile_ids)))
            db.execute(delete(ForecastObservation).where(ForecastObservation.profile_reference.in_(profile_ids)))
            # Keep aggregate audit events only after removing the deleted
            # account/profile references. No birth details are ever audited.
            db.execute(
                update(AdminAuditLog)
                .where(AdminAuditLog.target_profile_id.in_(profile_ids))
                .values(target_profile_id=None)
            )

        db.execute(
            update(AdminAuditLog)
            .where(AdminAuditLog.target_user_id == user_id)
            .values(target_user_id=None)
        )
        # Do not retain audit entries made by a now-deleted administrator.
        db.execute(delete(AdminAuditLog).where(AdminAuditLog.admin_user_id == user_id))
        db.execute(delete(AccountSession).where(AccountSession.user_id == user_id))
        db.execute(delete(AccountProfile).where(AccountProfile.user_id == user_id))
        db.delete(user)
        db.commit()
