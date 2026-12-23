"""Two approvals before a knowledge entry is published.

Revision ID: 0009_two_stage_approval
Revises: 0008_regulation_relation_scope
Create Date: 2026-12-23

The mentor's decision (DEC-20261223-01): the owner team's lead approves first, then the Kasi MP
or the Kasubdit PMP completes it. The lead's approval gets its own columns; ``decided_by`` keeps
the second approval. The check is NOT VALID, so publications approved before this rule by one
person stay as they are while every new or changed row must satisfy it.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0009_two_stage_approval"
down_revision: str | None = "0008_regulation_relation_scope"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "approval_requests"
FK = "fk_approval_requests_lead_approved_by_users"
INDEX = "ix_approval_requests_lead_approved_by"
CHECK = "ck_approval_requests_two_approvals"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("lead_approved_by", sa.UUID(), nullable=True))
    op.add_column(TABLE, sa.Column("lead_approved_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column(TABLE, sa.Column("lead_approval_reason", sa.Text(), nullable=True))
    op.create_foreign_key(op.f(FK), TABLE, "users", ["lead_approved_by"], ["id"])
    op.create_index(op.f(INDEX), TABLE, ["lead_approved_by"], unique=False)
    op.execute(
        f"ALTER TABLE {TABLE} ADD CONSTRAINT {CHECK} CHECK ("
        "status <> 'APPROVED' OR request_type <> 'KNOWLEDGE_PUBLICATION'"
        " OR (lead_approved_by IS NOT NULL AND lead_approved_by <> decided_by)) NOT VALID"
    )


def downgrade() -> None:
    op.drop_constraint(op.f(CHECK), TABLE, type_="check")
    op.drop_index(op.f(INDEX), table_name=TABLE)
    op.drop_constraint(op.f(FK), TABLE, type_="foreignkey")
    op.drop_column(TABLE, "lead_approval_reason")
    op.drop_column(TABLE, "lead_approved_at")
    op.drop_column(TABLE, "lead_approved_by")
