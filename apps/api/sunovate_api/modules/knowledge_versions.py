"""New versions, draft text and archiving of knowledge entries (DEC-20261228-01).

A published entry is never edited in place: a correction is a new draft that points at the
entry it replaces. The old entry stays published until the new one has both approvals
(``approvals.decide``). Drafting a new version needs ``document:version``, which ordinary staff do
not have; they write and correct their own drafts (DEC-20261228-03).
"""

from __future__ import annotations

import re
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import Field, field_validator

from ..authz.dependencies import Ctx, require
from ..authz.principal import Principal
from ..context import AppContext
from ..core.errors import invalid_state, permission_denied, revision_conflict
from ..core.responses import ApiModel, envelope
from ..store.records import (
    ApprovalRequest,
    DocumentReference,
    DocumentVersion,
    KnowledgeEntry,
    RegulationRelation,
    utcnow,
)
from ._common import readable_or_404
from .approvals import ARCHIVING, is_team_lead_of, pending_archiving
from .knowledge import _detail_view, check_draft_author, open_version, reject_instruction_like
from .knowledge_text import (
    MAX_SECTIONS,
    KnowledgeSection,
    add_version,
    all_documents,
    joined_text,
    save_sections,
)

router = APIRouter(prefix="/knowledge", tags=["knowledge entries"])

_VERSION_LABEL = re.compile(r"^v(\d+)(?:\.\d+)?$")


def next_version_label(label: str) -> str:
    """v1.0 -> v2.0; an unknown pattern keeps its text and gets a suffix."""
    match = _VERSION_LABEL.match(label)
    return f"v{int(match.group(1)) + 1}.0" if match else f"{label[:50]} (revisi)"


def _writable(ctx: AppContext, principal: Principal, entry_id: UUID) -> KnowledgeEntry:
    entry = readable_or_404(ctx, principal, KnowledgeEntry, entry_id, "Knowledge")
    if not ctx.authz.can_write(principal, entry):
        ctx.authz.deny_write(principal, entry, "knowledge_entry")
    return entry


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
        documents = all_documents(ctx, principal, old)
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
            add_version(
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
        Depends(require("knowledge:update", "document:create", resource="knowledge_entry")),
    ],
) -> dict[str, Any]:
    """Replace the text of a draft. Each save is a new document version; earlier text is kept."""
    # Checked before the transaction, so that the audit row survives the refusal.
    checked = _writable(ctx, principal, entry_id)
    check_draft_author(ctx, principal, checked)
    if checked.metadata_only:
        raise invalid_state("Dokumen ini hanya mencatat sampul; isinya tidak disimpan")
    reject_instruction_like(ctx, principal, joined_text(body.sections))
    with ctx.store.transaction():
        entry = _writable(ctx, principal, entry_id)
        if entry.lifecycle_status != "DRAFT":
            raise invalid_state("Hanya pengetahuan berstatus draf yang dapat diubah")
        updated = ctx.store.update_revisioned(
            KnowledgeEntry,
            entry.id,
            expected_revision=body.revision,
            changes={},
            actor_id=principal.user_id,
            expected_state={"lifecycle_status": "DRAFT"},
        )
        save_sections(ctx, principal, updated, body.sections)
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="UPDATE_SECTIONS",
            entity_type="knowledge_entry",
            entity_id=entry.id,
            detail={"sectionCount": len(body.sections)},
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
    """Withdraw a draft, or ask for a published entry to be archived. Nothing is deleted.

    A draft was never in use, so its author, the team lead or the Kasi MP withdraws it directly.
    A published entry stays in force until the Kasi MP or the Kasubdit PMP approves the request of
    the owner team's lead (mentor, DEC-20261228-05).
    """
    with ctx.store.transaction():
        entry = _writable(ctx, principal, entry_id)
        if entry.lifecycle_status == "PUBLISHED":
            request = _request_archiving(ctx, principal, entry, body)
            return envelope(
                _detail_view(ctx, principal, entry), approvalRequestId=str(request.id)
            )
        own_draft = entry.lifecycle_status == "DRAFT" and entry.owner_user_id == principal.user_id
        if not (own_draft or is_team_lead_of(principal, entry.owner_team_id)):
            ctx.authz.require(principal, "knowledge:archive", resource="knowledge_entry")
        if entry.lifecycle_status == "IN_REVIEW":
            raise invalid_state("Kembalikan dahulu pengajuannya sebelum mengarsipkan")
        if entry.lifecycle_status != "DRAFT":
            raise invalid_state("Pengetahuan ini sudah diganti atau diarsipkan")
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
            expected_state={"lifecycle_status": "DRAFT"},
        )
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="ARCHIVE",
            entity_type="knowledge_entry",
            entity_id=updated.id,
            detail={"previousStatus": "DRAFT"},
        )
        view = _detail_view(ctx, principal, updated)
    return envelope(view)


def _request_archiving(
    ctx: AppContext, principal: Principal, entry: KnowledgeEntry, body: KnowledgeArchive
) -> ApprovalRequest:
    """The lead's request counts as the first of the two approvals."""
    if not is_team_lead_of(principal, entry.owner_team_id):
        ctx.store.audit_denial(
            actor_user_id=principal.user_id,
            action="ACCESS_DENIED",
            entity_type="knowledge_entry",
            entity_id=entry.id,
            detail={"reason": "archiving_starts_with_team_lead"},
        )
        raise permission_denied("Arsip bahan terbit diajukan oleh ketua tim pemilik")
    ctx.authz.require(principal, "approval:request", resource="approval_request")
    if body.revision != entry.revision:
        raise revision_conflict(entry.revision)
    if pending_archiving(ctx, entry) is not None:
        raise invalid_state("Arsip bahan ini sudah diajukan dan menunggu persetujuan")
    request = ApprovalRequest(
        request_type=ARCHIVING,
        target_entity_type="knowledge_entry",
        target_entity_id=entry.id,
        requested_by=principal.user_id,
        owner_team_id=entry.owner_team_id,
        owner_user_id=principal.user_id,
        classification_code=entry.classification_code,
        created_by=principal.user_id,
        lead_approved_by=principal.user_id,
        lead_approved_at=utcnow(),
        lead_approval_reason=body.reason,
        payload={"knowledgeRevision": entry.revision},
        data_origin="USER_ENTERED",
    )
    ctx.store.insert(request)
    ctx.store.audit(
        actor_user_id=principal.user_id,
        action="REQUEST_ARCHIVE",
        entity_type="knowledge_entry",
        entity_id=entry.id,
        detail={"approvalRequestId": str(request.id)},
    )
    return request
