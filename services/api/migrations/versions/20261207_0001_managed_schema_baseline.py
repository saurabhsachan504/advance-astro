"""Baseline schema for API-managed PostgreSQL tables.

This revision intentionally manages only the SQLAlchemy tables used by the
current API.  Older bootstrap tables in ``infra/postgres/init.sql`` are left
untouched because they are not owned by the current ORM.
"""

from alembic import op
import sqlalchemy as sa


revision = "20261207_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "forecast_observations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("profile_reference", sa.String(length=128), nullable=False),
        sa.Column("prediction", sa.Text(), nullable=False),
        sa.Column("rule_key", sa.String(length=160), nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("contact_address", sa.String(length=255), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("feedback_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("followup_sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_forecast_observations_profile_reference", "forecast_observations", ["profile_reference"])
    op.create_index("ix_forecast_observations_rule_key", "forecast_observations", ["rule_key"])
    op.create_index("ix_forecast_observations_due_at", "forecast_observations", ["due_at"])
    op.create_index("ix_forecast_observations_status", "forecast_observations", ["status"])

    op.create_table(
        "rule_feedback_stats",
        sa.Column("rule_key", sa.String(length=160), nullable=False),
        sa.Column("confirmed_count", sa.Integer(), nullable=False),
        sa.Column("declined_count", sa.Integer(), nullable=False),
        sa.Column("uncertain_count", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("rule_key"),
    )

    op.create_table(
        "profile_evidence_ledger",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("profile_reference", sa.String(length=128), nullable=False),
        sa.Column("chart_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("domain", sa.String(length=48), nullable=False),
        sa.Column("evidence", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("profile_reference", "chart_fingerprint", "domain", name="uq_profile_evidence_domain"),
    )
    op.create_index("ix_profile_evidence_ledger_profile_reference", "profile_evidence_ledger", ["profile_reference"])
    op.create_index("ix_profile_evidence_ledger_chart_fingerprint", "profile_evidence_ledger", ["chart_fingerprint"])
    op.create_index("ix_profile_evidence_ledger_domain", "profile_evidence_ledger", ["domain"])

    op.create_table(
        "account_users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("google_subject", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=240), nullable=True),
        sa.Column("avatar_url", sa.String(length=1000), nullable=True),
        sa.Column("email_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_signed_in_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_account_users_google_subject", "account_users", ["google_subject"], unique=True)
    op.create_index("ix_account_users_email", "account_users", ["email"], unique=True)

    op.create_table(
        "account_sessions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("token_digest", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["account_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_account_sessions_user_id", "account_sessions", ["user_id"])
    op.create_index("ix_account_sessions_token_digest", "account_sessions", ["token_digest"], unique=True)
    op.create_index("ix_account_sessions_expires_at", "account_sessions", ["expires_at"])

    op.create_table(
        "account_profiles",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("client_profile_id", sa.String(length=128), nullable=True),
        sa.Column("encrypted_payload", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["account_users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "client_profile_id", name="uq_account_profile_client_id"),
    )
    op.create_index("ix_account_profiles_user_id", "account_profiles", ["user_id"])

    op.create_table(
        "admin_audit_logs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("admin_user_id", sa.String(length=36), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("target_user_id", sa.String(length=36), nullable=True),
        sa.Column("target_profile_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["admin_user_id"], ["account_users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_profile_id"], ["account_profiles.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["target_user_id"], ["account_users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_admin_audit_logs_admin_user_id", "admin_audit_logs", ["admin_user_id"])
    op.create_index("ix_admin_audit_logs_action", "admin_audit_logs", ["action"])
    op.create_index("ix_admin_audit_logs_target_user_id", "admin_audit_logs", ["target_user_id"])
    op.create_index("ix_admin_audit_logs_target_profile_id", "admin_audit_logs", ["target_profile_id"])
    op.create_index("ix_admin_audit_logs_created_at", "admin_audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_table("admin_audit_logs")
    op.drop_table("account_profiles")
    op.drop_table("account_sessions")
    op.drop_table("account_users")
    op.drop_table("profile_evidence_ledger")
    op.drop_table("rule_feedback_stats")
    op.drop_table("forecast_observations")
