"""Add reviewed source-library records for external RAG material.

Revision ID: 20261208_0002
Revises: 20261207_0001
"""

from alembic import op
import sqlalchemy as sa


revision = "20261208_0002"
down_revision = "20261207_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "knowledge_sources",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("work_title", sa.String(length=300), nullable=False),
        sa.Column("author_or_editor", sa.String(length=300), nullable=False),
        sa.Column("translator", sa.String(length=300), nullable=True),
        sa.Column("edition", sa.String(length=180), nullable=False),
        sa.Column("publication_year", sa.Integer(), nullable=True),
        sa.Column("text_language", sa.String(length=24), nullable=False),
        sa.Column("source_type", sa.String(length=40), nullable=False),
        sa.Column("license_status", sa.String(length=48), nullable=False),
        sa.Column("source_url", sa.String(length=1000), nullable=False),
        sa.Column("download_url", sa.String(length=1000), nullable=False),
        sa.Column("license_reference", sa.String(length=1000), nullable=False),
        sa.Column("storage_key", sa.String(length=260), nullable=True),
        sa.Column("sha256", sa.String(length=64), nullable=True),
        sa.Column("file_size_bytes", sa.Integer(), nullable=True),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reviewer", sa.String(length=200), nullable=True),
        sa.Column("reviewed_on", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_knowledge_sources_slug", "knowledge_sources", ["slug"], unique=True)
    op.create_index("ix_knowledge_sources_sha256", "knowledge_sources", ["sha256"])
    op.create_index("ix_knowledge_sources_status", "knowledge_sources", ["status"])

    op.create_table(
        "knowledge_source_chunks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_id", sa.String(length=36), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("chapter", sa.String(length=300), nullable=True),
        sa.Column("page_start", sa.Integer(), nullable=False),
        sa.Column("page_end", sa.Integer(), nullable=False),
        sa.Column("topic", sa.String(length=100), nullable=True),
        sa.Column("language", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("reviewer", sa.String(length=200), nullable=True),
        sa.Column("reviewed_on", sa.DateTime(timezone=True), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("qdrant_point_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_id"], ["knowledge_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_id", "ordinal", name="uq_knowledge_source_chunk_ordinal"),
        sa.UniqueConstraint("qdrant_point_id", name="uq_knowledge_source_chunk_qdrant_point_id"),
    )
    op.create_index("ix_knowledge_source_chunks_source_id", "knowledge_source_chunks", ["source_id"])
    op.create_index("ix_knowledge_source_chunks_status", "knowledge_source_chunks", ["status"])


def downgrade() -> None:
    op.drop_table("knowledge_source_chunks")
    op.drop_table("knowledge_sources")
