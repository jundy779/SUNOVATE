"""New versions, draft text and archiving of knowledge entries (DEC-20261228-01).

A published entry is never edited in place: a correction is a new draft that points at the
entry it replaces. The old entry stays published until the new one has both approvals
(``approvals.decide``). Drafting a new version and changing draft text need ``document:version``,
which ordinary staff do not have.
"""

from __future__ import annotations

import json
import re
from hashlib import sha256
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import Field, field_validator

from ..authz.dependencies import Ctx, require
from ..authz.principal import Principal
from ..context import AppContext
from ..core.errors import invalid_state, permission_denied
from ..core.responses import ApiModel, envelope
from ..store.records import (
    DocumentChunk,
    DocumentReference,
    DocumentVersion,
    KnowledgeEntry,
    RegulationRelation,
    utcnow,
)
from ._common import readable_or_404
from .approvals import is_team_lead_of
from .knowledge import _detail_view, open_version, reject_instruction_like

router = APIRouter(prefix="/knowledge", tags=["knowledge entries"])

MAX_SECTIONS = 80
MAX_SECTION_LENGTH = 8_000
_VERSION_LABEL = re.compile(r"^v(\d+)(?:\.\d+)?$")

ShortText = Annotated[str, Field(min_length=1, max_length=255)]


def next_version_label(label: str) -> str:
    """v1.0 -> v2.0; an unknown pattern keeps its text and gets a suffix."""
    match = _VERSION_LABEL.match(label)
    return f"v{int(match.group(1)) + 1}.0" if match else f"{label[:50]} (revisi)"


def _writable(ctx: AppContext, principal: Principal, entry_id: UUID) -> KnowledgeEntry:
    entry = readable_or_404(ctx, principal, KnowledgeEntry, entry_id, "Knowledge")
    if not ctx.authz.can_write(principal, entry):
        ctx.authz.deny_write(principal, entry, "knowledge_entry")
    return entry


def _all_documents(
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


def _add_version(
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


@router.post("/{entry_id}/new-version", status_code=201)
def create_new_version(
    entry_id: UUID,
    ctx: Ctx,
    principal: Annotated[
        Principal,
        Depends(
            require(
                "knowledge:create",
                "document:create",
                "document:version",
                resource="knowledge_entry",
            )
        ),
    ],
) -> dict[str, Any]:
    """Copy a published entry into a draft that will replace it once published."""
    with ctx.store.transaction():
        old = _writable(ctx, principal, entry_id)
        if old.lifecycle_status != "PUBLISHED":
            raise invalid_state("Versi baru hanya dapat dibuat dari pengetahuan yang sudah terbit")
        if open_version(ctx, old) is not None:
            raise invalid_state("Versi baru untuk pengetahuan ini sedang disusun")
        documents = _all_documents(ctx, principal, old)
        actor = principal.user_id
        entry = KnowledgeEntry(
            title=old.title,
            knowledge_type=old.knowledge_type,
            summary=old.summary,
            classification_code=old.classification_code,
            sharing_scope=old.sharing_scope,
            owner_team_id=old.owner_team_id,
            owner_user_id=actor,
            created_by=actor,
            updated_by=actor,
            version_label=next_version_label(old.version_label),
            effective_date=old.effective_date,
            source_note=old.source_note,
            tags=list(old.tags),
            metadata_only=old.metadata_only,
            # The team lead's "not downloadable" marker must survive a revision.
            download_allowed=old.download_allowed,
            replaces_id=old.id,
            data_origin="USER_ENTERED",
        )
        ctx.store.insert(entry)
        chunks = [] if old.metadata_only else ctx.store.chunks_of_entry(old.id)
        for source in documents:
            document = DocumentReference(
                knowledge_entry_id=entry.id,
                title=source.title,
                provider=source.provider,
                provider_location=source.provider_location,
                mime_type=source.mime_type,
                status=source.status,
                owner_team_id=source.owner_team_id,
                owner_user_id=actor,
                classification_code=source.classification_code,
                created_by=actor,
                updated_by=actor,
                data_origin="USER_ENTERED",
            )
            ctx.store.insert(document)
            current = next(
                (v for v in ctx.store.versions_of(source.id) if v.id == source.current_version_id),
                None,
            )
            if current is None:
                continue
            _add_version(
                ctx,
                principal,
                document,
                DocumentVersion(
                    document_reference_id=document.id,
                    version_label=entry.version_label,
                    checksum_sha256=current.checksum_sha256,
                    size_bytes=current.size_bytes,
                    provider_location=current.provider_location,
                    extraction_status=current.extraction_status,
                    created_by=actor,
                    data_origin="USER_ENTERED",
                ),
                [
                    (c.chunk_index, c.section_label, c.content)
                    for c in chunks
                    if c.document_version_id == current.id
                ],
            )
        for relation in ctx.store.regulation_relations(old.id):
            if relation.source_entry_id == old.id:
                ctx.store.add_regulation_relation(
                    RegulationRelation(
                        source_entry_id=entry.id,
                        target_entry_id=relation.target_entry_id,
                        relation_type=relation.relation_type,
                        scope_text=relation.scope_text,
                        note=relation.note,
                        created_by=actor,
                        data_origin="USER_ENTERED",
                    )
                )
        ctx.store.audit(
            actor_user_id=actor,
            action="NEW_VERSION",
            entity_type="knowledge_entry",
            entity_id=entry.id,
            detail={"replaces": str(old.id), "versionLabel": entry.version_label},
        )
        view = _detail_view(ctx, principal, entry)
    return envelope(view)


class KnowledgeSection(ApiModel):
    section_label: ShortText
    content: str = Field(min_length=1, max_length=MAX_SECTION_LENGTH)

    @field_validator("section_label", "content")
    @classmethod
    def _not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Judul dan isi bagian tidak boleh kosong")
        return value.strip()


class KnowledgeSectionsUpdate(ApiModel):
    revision: int = Field(ge=1)
    sections: list[KnowledgeSection] = Field(min_length=1, max_length=MAX_SECTIONS)


@router.put("/{entry_id}/sections")
def update_sections(
    entry_id: UUID,
    body: KnowledgeSectionsUpdate,
    ctx: Ctx,
    principal: Annotated[
        Principal,
        Depends(
            require(
                "knowledge:update",
                "document:create",
                "document:version",
                resource="knowledge_entry",
            )
        ),
    ],
) -> dict[str, Any]:
    """Replace the text of a draft. Each save is a new document version; earlier text is kept."""
    sections = [(s.section_label, s.content) for s in body.sections]
    checksum = sha256(json.dumps(sections, ensure_ascii=False).encode("utf-8")).hexdigest()
    actor = principal.user_id
    # Checked before the transaction, so that the audit row survives the refusal.
    checked = _writable(ctx, principal, entry_id)
    if checked.metadata_only:
        raise invalid_state("Dokumen ini hanya mencatat sampul; isinya tidak disimpan")
    reject_instruction_like(ctx, principal, "\n".join(f"{a}\n{b}" for a, b in sections))
    with ctx.store.transaction():
        entry = _writable(ctx, principal, entry_id)
        if entry.lifecycle_status != "DRAFT":
            raise invalid_state("Hanya pengetahuan berstatus draf yang dapat diubah")
        documents = _all_documents(ctx, principal, entry)
        if len(documents) > 1:
            raise invalid_state("Isi yang berasal dari beberapa dokumen tidak dapat diubah di sini")
        updated = ctx.store.update_revisioned(
            KnowledgeEntry,
            entry.id,
            expected_revision=body.revision,
            changes={},
            actor_id=actor,
            expected_state={"lifecycle_status": "DRAFT"},
        )
        typed_location = f"local://simulated/drafts/{entry.id}.txt"
        if documents:
            document = documents[0]
        else:
            document = DocumentReference(
                knowledge_entry_id=entry.id,
                title=entry.title,
                provider_location=typed_location,
                mime_type="text/plain",
                owner_team_id=entry.owner_team_id,
                owner_user_id=actor,
                classification_code=entry.classification_code,
                created_by=actor,
                updated_by=actor,
                data_origin="USER_ENTERED",
            )
            ctx.store.insert(document)
        same = next(
            (v for v in ctx.store.versions_of(document.id) if v.checksum_sha256 == checksum), None
        )
        if same is not None:  # back to a text that was saved before
            _set_current(ctx, principal, document, same.id)
        else:
            _add_version(
                ctx,
                principal,
                document,
                DocumentVersion(
                    document_reference_id=document.id,
                    version_label=entry.version_label,
                    checksum_sha256=checksum,
                    size_bytes=sum(len(b.encode("utf-8")) for _, b in sections),
                    # The text was typed here, so it no longer comes from the original file.
                    provider_location=typed_location,
                    created_by=actor,
                    data_origin="USER_ENTERED",
                ),
                [(index, label, content) for index, (label, content) in enumerate(sections)],
            )
        ctx.store.audit(
            actor_user_id=actor,
            action="UPDATE_SECTIONS",
            entity_type="knowledge_entry",
            entity_id=entry.id,
            detail={"sectionCount": len(sections)},
        )
        view = _detail_view(ctx, principal, updated)
    return envelope(view)


class KnowledgeArchive(ApiModel):
    revision: int = Field(ge=1)
    reason: str = Field(min_length=3, max_length=1000)

    @field_validator("reason")
    @classmethod
    def _real_reason(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("Alasan wajib diisi")
        return value.strip()


@router.post("/{entry_id}/archive")
def archive_knowledge(
    entry_id: UUID,
    body: KnowledgeArchive,
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("knowledge:update", resource="knowledge"))],
) -> dict[str, Any]:
    """Withdraw an entry from search and SAVI AI. Nothing is deleted.

    The owner team's lead decides, or the Kasi MP or the Kasubdit PMP (``knowledge:archive``).
    An author may also withdraw their own draft.
    """
    with ctx.store.transaction():
        entry = _writable(ctx, principal, entry_id)
        own_draft = entry.lifecycle_status == "DRAFT" and entry.owner_user_id == principal.user_id
        if not (
            own_draft
            or is_team_lead_of(principal, entry.owner_team_id)
            or principal.has("knowledge:archive")
        ):
            ctx.authz.require(principal, "knowledge:archive", resource="knowledge_entry")
        if entry.lifecycle_status == "IN_REVIEW":
            raise invalid_state("Kembalikan dahulu pengajuannya sebelum mengarsipkan")
        if entry.lifecycle_status not in {"DRAFT", "PUBLISHED"}:
            raise invalid_state("Pengetahuan ini sudah diganti atau diarsipkan")
        previous = entry.lifecycle_status
        updated = ctx.store.update_revisioned(
            KnowledgeEntry,
            entry.id,
            expected_revision=body.revision,
            changes={
                "lifecycle_status": "ARCHIVED",
                "archived_at": utcnow(),
                "archived_by": principal.user_id,
                "archive_reason": body.reason,
            },
            actor_id=principal.user_id,
            expected_state={"lifecycle_status": previous},
        )
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="ARCHIVE",
            entity_type="knowledge_entry",
            entity_id=updated.id,
            detail={"previousStatus": previous},
        )
        view = _detail_view(ctx, principal, updated)
    return envelope(view)
