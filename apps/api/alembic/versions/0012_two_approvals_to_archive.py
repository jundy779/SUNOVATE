"""Archiving a published entry needs two approvals.

Revision ID: 0012_two_approvals_to_archive
Revises: 0011_knowledge_versions_archive
Create Date: 2026-12-28

The mentor's decision (DEC-20261228-05): the owner team's lead asks for it, then the Kasi MP or the
Kasubdit PMP approves, as with a publication. The checks are added NOT VALID, like in revision 0009,
so rows decided under earlier rules stay as they are.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_two_approvals_to_archive"
down_revision: str | None = "0011_knowledge_versions_archive"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLE = "approval_requests"
OPEN_ARCHIVE = "uq_approval_requests_open_archive"
OTHER_TYPES = "'HERMES_WRITE_ACTION','DOCUMENT_VERSION','ACCESS_EXCEPTION'"


def _set_checks(two_approval_types: str) -> None:
    checks = {
        "request_type": f"request_type IN ({two_approval_types},{OTHER_TYPES})",
        "two_approvals": f"status <> 'APPROVED' OR request_type NOT IN ({two_approval_types})"
        " OR (lead_approved_by IS NOT NULL AND lead_approved_by <> decided_by)",
    }
    for name, condition in checks.items():
        op.drop_constraint(op.f(f"ck_{TABLE}_{name}"), TABLE, type_="check")
        op.execute(
            f"ALTER TABLE {TABLE} ADD CONSTRAINT ck_{TABLE}_{name} CHECK ({condition}) NOT VALID"
        )


def upgrade() -> None:
    _set_checks("'KNOWLEDGE_PUBLICATION','KNOWLEDGE_ARCHIVE'")
    op.create_index(
        OPEN_ARCHIVE,
        TABLE,
        ["target_entity_id"],
        unique=True,
        postgresql_where=sa.text("request_type = 'KNOWLEDGE_ARCHIVE' AND status = 'PENDING'"),
    )


def downgrade() -> None:
    op.drop_index(OPEN_ARCHIVE, table_name=TABLE)
    _set_checks("'KNOWLEDGE_PUBLICATION'")
