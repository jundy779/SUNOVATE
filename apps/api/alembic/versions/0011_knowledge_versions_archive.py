"""New versions of a published knowledge entry, and archiving with a recorded reason.

Revision ID: 0011_knowledge_versions_archive
Revises: 0010_knowledge_download_allowed
Create Date: 2026-12-28

DEC-20261228-01: a published entry is never edited in place. A new version is a draft that points
at the entry it replaces; ``superseded_by_id`` (revision 0001) is set when that draft is published.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_knowledge_versions_archive"
down_revision: str | None = "0010_knowledge_download_allowed"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "knowledge_entries"
OPEN_VERSION = "uq_knowledge_entries_open_version"
FOREIGN_KEYS = {"replaces_id": "knowledge_entries", "archived_by": "users"}


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("replaces_id", sa.UUID(), nullable=True))
    op.add_column(TABLE, sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(TABLE, sa.Column("archived_by", sa.UUID(), nullable=True))
    op.add_column(TABLE, sa.Column("archive_reason", sa.Text(), nullable=True))
    for column, target in FOREIGN_KEYS.items():
        op.create_foreign_key(
            op.f(f"fk_{TABLE}_{column}_{target}"), TABLE, target, [column], ["id"]
        )
        op.create_index(op.f(f"ix_{TABLE}_{column}"), TABLE, [column], unique=False)
    op.create_index(
        OPEN_VERSION,
        TABLE,
        ["replaces_id"],
        unique=True,
        postgresql_where=sa.text("lifecycle_status IN ('DRAFT','IN_REVIEW')"),
    )


def downgrade() -> None:
    op.drop_index(OPEN_VERSION, table_name=TABLE)
    for column, target in FOREIGN_KEYS.items():
        op.drop_index(op.f(f"ix_{TABLE}_{column}"), table_name=TABLE)
        op.drop_constraint(op.f(f"fk_{TABLE}_{column}_{target}"), TABLE, type_="foreignkey")
    op.drop_column(TABLE, "archive_reason")
    op.drop_column(TABLE, "archived_by")
    op.drop_column(TABLE, "archived_at")
    op.drop_column(TABLE, "replaces_id")
