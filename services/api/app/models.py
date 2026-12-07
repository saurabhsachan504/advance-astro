from datetime import datetime
from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .database import Base

class ForecastObservation(Base):
    __tablename__ = "forecast_observations"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    profile_reference: Mapped[str] = mapped_column(String(128), index=True)
    prediction: Mapped[str] = mapped_column(Text)
    rule_key: Mapped[str] = mapped_column(String(160), index=True)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    contact_address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True)
    outcome: Mapped[str | None] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    feedback_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    followup_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class RuleFeedbackStat(Base):
    __tablename__ = "rule_feedback_stats"
    rule_key: Mapped[str] = mapped_column(String(160), primary_key=True)
    confirmed_count: Mapped[int] = mapped_column(Integer, default=0)
    declined_count: Mapped[int] = mapped_column(Integer, default=0)
    uncertain_count: Mapped[int] = mapped_column(Integer, default=0)


class ProfileEvidenceLedger(Base):
    """Minimal calculated-evidence memory for one browser profile and chart."""

    __tablename__ = "profile_evidence_ledger"
    __table_args__ = (
        UniqueConstraint("profile_reference", "chart_fingerprint", "domain", name="uq_profile_evidence_domain"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    profile_reference: Mapped[str] = mapped_column(String(128), index=True)
    chart_fingerprint: Mapped[str] = mapped_column(String(64), index=True)
    domain: Mapped[str] = mapped_column(String(48), index=True)
    evidence: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)


class AccountUser(Base):
    """A minimal account created only after Google has verified the identity."""

    __tablename__ = "account_users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    google_subject: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    display_name: Mapped[str | None] = mapped_column(String(240), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    last_signed_in_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)


class AccountSession(Base):
    """Opaque, revocable server session.  Only its SHA-256 digest is stored."""

    __tablename__ = "account_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("account_users.id", ondelete="CASCADE"), index=True)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AccountProfile(Base):
    """An account-owned birth profile with encrypted personal chart inputs."""

    __tablename__ = "account_profiles"
    __table_args__ = (
        UniqueConstraint("user_id", "client_profile_id", name="uq_account_profile_client_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("account_users.id", ondelete="CASCADE"), index=True)
    # Present only when an old browser-local profile is explicitly imported;
    # it makes that one-time migration idempotent without exposing its fields.
    client_profile_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    encrypted_payload: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)


class AdminAuditLog(Base):
    """A non-sensitive audit trail for privileged profile access.

    Do not put decrypted birth details in this table.  It records only who
    accessed which account/profile and when.
    """

    __tablename__ = "admin_audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    admin_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("account_users.id", ondelete="CASCADE"), index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    target_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("account_users.id", ondelete="SET NULL"), nullable=True, index=True)
    target_profile_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("account_profiles.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, index=True)
