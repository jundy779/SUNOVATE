"""Text of a knowledge draft, typed section by section (DEC-20261228-01, DEC-20261228-03).

Every save is a new document version, so earlier text is kept.
"""

from __future__ import annotations

import json
from hashlib import sha256
from typing import Annotated
from uuid import UUID

from pydantic import Field, field_validator

from ..authz.principal import Principal
from ..context import AppContext
from ..core.errors import invalid_state, permission_denied
from ..core.responses import ApiModel
from ..store.records import DocumentChunk, DocumentReference, DocumentVersion, KnowledgeEntry

MAX_SECTIONS = 80
MAX_SECTION_LENGTH = 8_000


class KnowledgeSection(ApiModel):
    section_label: Annotated[str, Field(min_length=1, max_length=255)]
    content: str = Field(min_length=1, max_length=MAX_SECTION_LENGTH)

    @field_validator("section_label", "content")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Judul dan isi bagian tidak boleh kosong")
        return value.strip()


def joined_text(sections: list[KnowledgeSection]) -> str:
    return "\n".join(f"{s.section_label}\n{s.content}" for s in sections)


def all_documents(
    ctx: AppContext, principal: Principal, entry: KnowledgeEntry
) -> list[DocumentReference]:
    """Every document of the entry, refused when one is above the caller's clearance.

    Copying or rewriting only the visible part would silently drop the rest.
    """
    docs = ctx.store.list_governed(
        DocumentReference, where={"knowledge_entry_id": entry.id, "deleted_at": None}
    )
    if not all(
        ctx.authz.classification_allowed(principal.clearance_code, d.classification_code)
        for d in docs
    ):
        raise permission_denied("Sebagian dokumennya berada di atas batas akses informasi Anda")
    return docs


def add_version(
    ctx: AppContext,
    principal: Principal,
    document: DocumentReference,
    version: DocumentVersion,
    sections: list[tuple[int, str, str]],
) -> None:
    """Store a document version with its text and make it the current one."""
    assert document.knowledge_entry_id is not None
    ctx.store.insert(version)
    for index, label, content in sections:
        ctx.store.insert(
            DocumentChunk(
                document_version_id=version.id,
                knowledge_entry_id=document.knowledge_entry_id,
                chunk_index=index,
                section_label=label,
                content=content,
                data_origin="USER_ENTERED",
            )
        )
    _set_current(ctx, principal, document, version.id)


def _set_current(
    ctx: AppContext, principal: Principal, document: DocumentReference, version_id: UUID
) -> None:
    ctx.store.update_revisioned(
        DocumentReference,
        document.id,
        expected_revision=document.revision,
        changes={"current_version_id": version_id},
        actor_id=principal.user_id,
    )


def save_sections(
    ctx: AppContext,
    principal: Principal,
    entry: KnowledgeEntry,
    sections: list[KnowledgeSection],
) -> None:
    """Make ``sections`` the text of ``entry``. Call inside the transaction of the caller."""
    documents = all_documents(ctx, principal, entry)
    if len(documents) > 1:
        raise invalid_state("Isi yang berasal dari beberapa dokumen tidak dapat diubah di sini")
    actor = principal.user_id
    location = f"local://simulated/drafts/{entry.id}.txt"
    if documents:
        document = documents[0]
    else:
        document = DocumentReference(
            knowledge_entry_id=entry.id,
            title=entry.title,
            provider_location=location,
            mime_type="text/plain",
            owner_team_id=entry.owner_team_id,
            owner_user_id=actor,
            classification_code=entry.classification_code,
            created_by=actor,
            updated_by=actor,
            data_origin="USER_ENTERED",
        )
        ctx.store.insert(document)
    pairs = [(s.section_label, s.content) for s in sections]
    checksum = sha256(json.dumps(pairs, ensure_ascii=False).encode("utf-8")).hexdigest()
    same = next(
        (v for v in ctx.store.versions_of(document.id) if v.checksum_sha256 == checksum), None
    )
    if same is not None:  # back to a text that was saved before
        _set_current(ctx, principal, document, same.id)
        return
    add_version(
        ctx,
        principal,
        document,
        DocumentVersion(
            document_reference_id=document.id,
            version_label=entry.version_label,
            checksum_sha256=checksum,
            size_bytes=sum(len(content.encode("utf-8")) for _, content in pairs),
            # The text was typed here, so it no longer comes from the original file.
            provider_location=location,
            created_by=actor,
            data_origin="USER_ENTERED",
        ),
        [(index, label, content) for index, (label, content) in enumerate(pairs)],
    )
