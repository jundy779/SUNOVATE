"""Periodic review date on knowledge entries.

Revision ID: 0006_knowledge_review_date
Revises: 0005_revoked_tokens
Create Date: 2026-12-08

Meeting 2026-10-06: validated knowledge is reviewed periodically so outdated entries are updated
or archived. Each entry may carry the date of its next review (DEC-20261208-01).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006_knowledge_review_date"
down_revision: str | None = "0005_revoked_tokens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("knowledge_entries", sa.Column("next_review_date", sa.Date(), nullable=True))
    op.create_index(
        op.f("ix_knowledge_entries_next_review_date"),
        "knowledge_entries",
        ["next_review_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_knowledge_entries_next_review_date"), table_name="knowledge_entries")
    op.drop_column("knowledge_entries", "next_review_date")
