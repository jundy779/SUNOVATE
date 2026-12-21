"""Scope of a regulation relation (partial revocation).

Revision ID: 0008_regulation_relation_scope
Revises: 0007_knowledge_metadata_only
Create Date: 2026-12-21

PMK 111/2024 Pasal 30 angka 2 to 4 revokes only certain articles of PMK 168/2019, PMK 165/2022
and PMK 114/2023 (Kompilasi Peraturan SUN, p. 47). ``scope_text`` records the articles concerned;
NULL means the whole entry. Two relations from the same source to the same target with the same
type may now differ by scope, so the unique constraint becomes a unique index that includes it
(BR-42, DEC-20261221-02).
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_regulation_relation_scope"
down_revision: str | None = "0007_knowledge_metadata_only"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "regulation_relations"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("scope_text", sa.String(length=255), nullable=True))
    op.drop_constraint("uq_regulation_relations_source_target_type", TABLE, type_="unique")
    op.create_index(
        "uq_regulation_relations_source_target_type_scope",
        TABLE,
        [
            "source_entry_id",
            "target_entry_id",
            "relation_type",
            sa.text("coalesce(scope_text, '')"),
        ],
        unique=True,
    )


def downgrade() -> None:
    # Fails if relations differing only by scope exist; remove those first.
    op.drop_index("uq_regulation_relations_source_target_type_scope", table_name=TABLE)
    op.create_unique_constraint(
        "uq_regulation_relations_source_target_type",
        TABLE,
        ["source_entry_id", "target_entry_id", "relation_type"],
    )
    op.drop_column(TABLE, "scope_text")
