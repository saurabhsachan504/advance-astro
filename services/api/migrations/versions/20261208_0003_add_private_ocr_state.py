"""Add private OCR state for reviewed knowledge documents.

Revision ID: 20261208_0003
Revises: 20261208_0002
"""

from alembic import op
import sqlalchemy as sa


revision = "20261208_0003"
down_revision = "20261208_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_sources", sa.Column("ocr_storage_key", sa.String(length=260), nullable=True))
    op.add_column("knowledge_sources", sa.Column("ocr_sha256", sa.String(length=64), nullable=True))
    op.add_column("knowledge_sources", sa.Column("ocr_page_count", sa.Integer(), nullable=True))
    op.add_column(
        "knowledge_sources",
        sa.Column("text_quality_status", sa.String(length=32), nullable=False, server_default="unassessed"),
    )


def downgrade() -> None:
    op.drop_column("knowledge_sources", "text_quality_status")
    op.drop_column("knowledge_sources", "ocr_page_count")
    op.drop_column("knowledge_sources", "ocr_sha256")
    op.drop_column("knowledge_sources", "ocr_storage_key")
