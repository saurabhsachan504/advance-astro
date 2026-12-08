"""Restricted operator access for support and privacy administration.

The normal profile API remains account-scoped.  This module is intentionally
separate: it is enabled only for verified Google accounts in the server-side
``ADMIN_GOOGLE_EMAILS`` allow-list and writes an audit event whenever decrypted
profile information is revealed.
"""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from fastapi import HTTPException, Request
from sqlalchemy import func, or_, select

from .auth import current_user
from .config import Settings
from .database import SessionLocal
from .models import AccountProfile, AccountUser, AdminAuditLog
from .profile_storage import _decode


def require_admin(request: Request, settings: Settings) -> dict:
    user = current_user(request)
    if not user:
        raise HTTPException(status_code=401, detail="Sign in with Google to continue")
    if not settings.is_admin_email(user.get("email")):
        # Do not disclose the configured admin list or whether it is empty.
        raise HTTPException(status_code=403, detail="This account is not authorised for the admin dashboard")
    return user


def _audit(
    admin_user_id: str,
    action: str,
    target_user_id: str | None = None,
    target_profile_id: str | None = None,
) -> None:
    with SessionLocal() as db:
        db.add(
            AdminAuditLog(
                id=str(uuid4()),
                admin_user_id=admin_user_id,
                action=action,
                target_user_id=target_user_id,
                target_profile_id=target_profile_id,
            )
        )
        db.commit()


def record_admin_action(admin_user_id: str, action: str) -> None:
    """Record non-profile privileged actions without exposing source contents."""
    _audit(admin_user_id, action)


def dashboard_overview(admin_user_id: str) -> dict:
    with SessionLocal() as db:
        user_count = int(db.scalar(select(func.count()).select_from(AccountUser)) or 0)
        profile_count = int(db.scalar(select(func.count()).select_from(AccountProfile)) or 0)
        events = db.scalars(
            select(AdminAuditLog)
            .where(AdminAuditLog.admin_user_id == admin_user_id)
            .order_by(AdminAuditLog.created_at.desc())
            .limit(12)
        ).all()
        return {
            "users_total": user_count,
            "profiles_total": profile_count,
            "recent_access": [
                {
                    "action": event.action,
                    "target_user_id": event.target_user_id,
                    "target_profile_id": event.target_profile_id,
                    "created_at": event.created_at.isoformat(),
                }
                for event in events
            ],
        }


def list_users(admin_user_id: str, query: str = "", limit: int = 100) -> list[dict]:
    cleaned = query.strip()[:120]
    with SessionLocal() as db:
        profile_counts = (
            select(AccountProfile.user_id.label("user_id"), func.count(AccountProfile.id).label("profile_count"))
            .group_by(AccountProfile.user_id)
            .subquery()
        )
        statement = (
            select(AccountUser, func.coalesce(profile_counts.c.profile_count, 0))
            .outerjoin(profile_counts, profile_counts.c.user_id == AccountUser.id)
            .order_by(AccountUser.updated_at.desc())
            .limit(limit)
        )
        if cleaned:
            match = f"%{cleaned}%"
            statement = statement.where(or_(AccountUser.email.ilike(match), AccountUser.display_name.ilike(match)))
        rows = db.execute(statement).all()
        result = [
            {
                "id": user.id,
                "email": user.email,
                "name": user.display_name or user.email.split("@", 1)[0],
                "profile_count": int(profile_count),
                "created_at": user.created_at.isoformat(),
                "last_signed_in_at": user.last_signed_in_at.isoformat(),
            }
            for user, profile_count in rows
        ]
    _audit(admin_user_id, "user_directory_viewed")
    return result


def decrypted_profiles_for_user(admin_user_id: str, target_user_id: str, settings: Settings) -> dict:
    with SessionLocal() as db:
        owner = db.get(AccountUser, target_user_id)
        if owner is None:
            raise HTTPException(status_code=404, detail="Account was not found")
        rows = db.scalars(
            select(AccountProfile)
            .where(AccountProfile.user_id == target_user_id)
            .order_by(AccountProfile.updated_at.desc())
        ).all()
        profiles = [_decode(row, settings) for row in rows]
        owner_payload = {
            "id": owner.id,
            "email": owner.email,
            "name": owner.display_name or owner.email.split("@", 1)[0],
        }
        profile_ids = [row.id for row in rows]

    # Audit only after a successful decrypt; it never contains personal data.
    if profile_ids:
        for profile_id in profile_ids:
            _audit(admin_user_id, "profile_revealed", target_user_id, profile_id)
    else:
        _audit(admin_user_id, "empty_profile_list_viewed", target_user_id)
    return {"owner": owner_payload, "profiles": profiles}
