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


class KnowledgeSource(Base):
    """A licensed or public-domain document before it becomes chat knowledge.

    Source files are never retrievable by the visitor-facing RAG endpoint.
    A source moves through registered -> downloaded -> review -> indexed, with
    individual chunks approved separately.
    """

    __tablename__ = "knowledge_sources"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    slug: Mapped[str] = mapped_column(String(120), unique=True, index=True)
    work_title: Mapped[str] = mapped_column(String(300))
    author_or_editor: Mapped[str] = mapped_column(String(300))
    translator: Mapped[str | None] = mapped_column(String(300), nullable=True)
    edition: Mapped[str] = mapped_column(String(180))
    publication_year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    text_language: Mapped[str] = mapped_column(String(24))
    source_type: Mapped[str] = mapped_column(String(40), default="public_domain")
    license_status: Mapped[str] = mapped_column(String(48), default="public_domain_verified")
    source_url: Mapped[str] = mapped_column(String(1000))
    download_url: Mapped[str] = mapped_column(String(1000))
    license_reference: Mapped[str] = mapped_column(String(1000))
    storage_key: Mapped[str | None] = mapped_column(String(260), nullable=True)
    ocr_storage_key: Mapped[str | None] = mapped_column(String(260), nullable=True)
    sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    ocr_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ocr_page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    text_quality_status: Mapped[str] = mapped_column(String(32), default="unassessed", server_default="unassessed")
    status: Mapped[str] = mapped_column(String(32), default="registered", index=True)
    reviewer: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reviewed_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)


class KnowledgeSourceChunk(Base):
    """A human-reviewable page/chapter passage belonging to one source."""

    __tablename__ = "knowledge_source_chunks"
    __table_args__ = (
        UniqueConstraint("source_id", "ordinal", name="uq_knowledge_source_chunk_ordinal"),
        UniqueConstraint("qdrant_point_id", name="uq_knowledge_source_chunk_qdrant_point_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    source_id: Mapped[str] = mapped_column(String(36), ForeignKey("knowledge_sources.id", ondelete="CASCADE"), index=True)
    ordinal: Mapped[int] = mapped_column(Integer)
    # Keep the machine output immutable for the reviewer audit trail. `text`
    # is the cleaned, reviewer-editable version that alone may be indexed.
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    text: Mapped[str] = mapped_column(Text)
    chapter: Mapped[str | None] = mapped_column(String(300), nullable=True)
    page_start: Mapped[int] = mapped_column(Integer)
    page_end: Mapped[int] = mapped_column(Integer)
    topic: Mapped[str | None] = mapped_column(String(100), nullable=True)
    language: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(24), default="draft", index=True)
    quality_status: Mapped[str] = mapped_column(String(32), default="unassessed", server_default="unassessed")
    reviewer: Mapped[str | None] = mapped_column(String(200), nullable=True)
    reviewed_on: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    qdrant_point_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
