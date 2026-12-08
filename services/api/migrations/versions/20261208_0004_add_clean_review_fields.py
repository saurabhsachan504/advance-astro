"""Keep raw OCR separate from cleaned review text.

Revision ID: 20261208_0004
Revises: 20261208_0003
"""

from alembic import op
import sqlalchemy as sa


revision = "20261208_0004"
down_revision = "20261208_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("knowledge_source_chunks", sa.Column("raw_text", sa.Text(), nullable=True))
    op.add_column(
        "knowledge_source_chunks",
        sa.Column("quality_status", sa.String(length=32), nullable=False, server_default="unassessed"),
    )


def downgrade() -> None:
    op.drop_column("knowledge_source_chunks", "quality_status")
    op.drop_column("knowledge_source_chunks", "raw_text")
