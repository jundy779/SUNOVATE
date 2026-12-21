"""Cover-and-metadata-only knowledge entries.

Revision ID: 0007_knowledge_metadata_only
Revises: 0006_knowledge_review_date
Create Date: 2026-12-21

Meeting 2026-10-06: some highly sensitive documents, such as the Juknis Penetapan Hasil Lelang,
are represented by their cover and metadata only. Such an entry stores no document text, has no
sections, and is never retrieved by SAVI AI (DEC-20261221-01).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_knowledge_metadata_only"
down_revision: str | None = "0006_knowledge_review_date"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "knowledge_entries",
        sa.Column("metadata_only", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )


def downgrade() -> None:
    op.drop_column("knowledge_entries", "metadata_only")
