from datetime import datetime, timedelta

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401 - registers ORM tables
from app.config import Settings
from app.database import Base
from app.models import (
    AccountProfile,
    AccountSession,
    AccountUser,
    AdminAuditLog,
    ForecastObservation,
    ProfileEvidenceLedger,
)
from app.privacy_controls import delete_account_data, export_account_data
from app.profile_storage import _encrypt
from app.schemas import AccountDeletionRequest


def _database(monkeypatch):
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    sessions = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    monkeypatch.setattr("app.privacy_controls.SessionLocal", sessions)
    return sessions


def _seed(sessions, settings: Settings):
    now = datetime.utcnow()
    with sessions() as db:
        db.add_all(
            [
                AccountUser(
                    id="user-1",
                    google_subject="google-user-1",
                    email="person@example.com",
                    display_name="Private Person",
                    email_verified=True,
                    created_at=now,
                    updated_at=now,
                    last_signed_in_at=now,
                ),
                AccountUser(
                    id="admin-1",
                    google_subject="google-admin-1",
                    email="operator@example.com",
                    display_name="Operator",
                    email_verified=True,
                    created_at=now,
                    updated_at=now,
                    last_signed_in_at=now,
                ),
                AccountProfile(
                    id="profile-1",
                    user_id="user-1",
                    encrypted_payload=_encrypt(
                        {
                            "name": "Private Person",
                            "relationship": "Self",
                            "birth_datetime": "1995-08-15T10:30:00",
                            "place": "New Delhi",
                            "timezone": "Asia/Kolkata",
                            "latitude": 28.6139,
                            "longitude": 77.209,
                        },
                        settings,
                    ),
                    created_at=now,
                    updated_at=now,
                ),
                AccountSession(
                    id="session-1",
                    user_id="user-1",
                    token_digest="token-digest",
                    expires_at=now + timedelta(days=1),
                    created_at=now,
                    last_seen_at=now,
                ),
                ForecastObservation(
                    id="forecast-1",
                    profile_reference="profile-1",
                    prediction="A private forecast",
                    rule_key="marriage-window",
                    due_at=now + timedelta(days=30),
                    status="pending",
                    created_at=now,
                ),
                ProfileEvidenceLedger(
                    id="evidence-1",
                    profile_reference="profile-1",
                    chart_fingerprint="fingerprint",
                    domain="marriage",
                    evidence={"fact": "calculated"},
                    created_at=now,
                    updated_at=now,
                ),
                AdminAuditLog(
                    id="audit-1",
                    admin_user_id="admin-1",
                    action="profile_revealed",
                    target_user_id="user-1",
                    target_profile_id="profile-1",
                    created_at=now,
                ),
            ]
        )
        db.commit()


def test_account_export_decrypts_only_the_callers_portable_data(monkeypatch):
    sessions = _database(monkeypatch)
    settings = Settings(field_encryption_key=Fernet.generate_key().decode("ascii"))
    _seed(sessions, settings)

    payload = export_account_data("user-1", settings)

    assert payload["account"] == {
        "id": "user-1",
        "email": "person@example.com",
        "display_name": "Private Person",
        "provider": "google",
        "created_at": payload["account"]["created_at"],
        "updated_at": payload["account"]["updated_at"],
    }
    assert payload["profiles"][0]["name"] == "Private Person"
    assert payload["profiles"][0]["place"] == "New Delhi"
    assert payload["forecast_feedback"][0]["prediction"] == "A private forecast"
    assert payload["calculated_evidence"][0]["evidence"] == {"fact": "calculated"}
    assert "Google subject identifier" in payload["excluded"]
    assert "google_subject" not in payload["account"]


def test_account_deletion_erases_owned_records_and_unlinks_audit_targets(monkeypatch):
    sessions = _database(monkeypatch)
    settings = Settings(field_encryption_key=Fernet.generate_key().decode("ascii"))
    _seed(sessions, settings)

    delete_account_data("user-1", "person@example.com")

    with sessions() as db:
        assert db.get(AccountUser, "user-1") is None
        assert db.scalar(select(AccountProfile).where(AccountProfile.id == "profile-1")) is None
        assert db.scalar(select(AccountSession).where(AccountSession.id == "session-1")) is None
        assert db.scalar(select(ForecastObservation).where(ForecastObservation.id == "forecast-1")) is None
        assert db.scalar(select(ProfileEvidenceLedger).where(ProfileEvidenceLedger.id == "evidence-1")) is None
        audit = db.get(AdminAuditLog, "audit-1")
        assert audit is not None
        assert audit.target_user_id is None
        assert audit.target_profile_id is None


def test_account_deletion_requires_the_exact_signed_in_email(monkeypatch):
    sessions = _database(monkeypatch)
    settings = Settings(field_encryption_key=Fernet.generate_key().decode("ascii"))
    _seed(sessions, settings)

    with pytest.raises(HTTPException, match="Enter the signed-in email"):
        delete_account_data("user-1", "wrong@example.com")

    with sessions() as db:
        assert db.get(AccountUser, "user-1") is not None


def test_account_deletion_request_requires_the_delete_confirmation_word():
    with pytest.raises(ValidationError):
        AccountDeletionRequest(confirmation="ERASE", email="person@example.com")

    assert AccountDeletionRequest(confirmation="DELETE", email="person@example.com").confirmation == "DELETE"
