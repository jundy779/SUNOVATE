"""Mark knowledge entries that cannot be downloaded.

Revision ID: 0010_knowledge_download_allowed
Revises: 0009_two_stage_approval
Create Date: 2026-12-23

The mentor's decision (DEC-20261223-02): documents are stored in full, but some cannot be
downloaded, as proposed by the owner team's lead. Such an entry stays readable, also by SAVI AI.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_knowledge_download_allowed"
down_revision: str | None = "0009_two_stage_approval"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "knowledge_entries",
        sa.Column("download_allowed", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )


def downgrade() -> None:
    op.drop_column("knowledge_entries", "download_allowed")
