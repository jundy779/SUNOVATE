"""Knowledge entries: list, detail, create draft, update draft, submit for review."""

from __future__ import annotations

from datetime import date, timedelta
from hashlib import sha256
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from pydantic import Field, field_validator, model_validator

from ..authz.dependencies import Ctx, require
from ..authz.principal import Principal
from ..context import AppContext
from ..core.errors import ApiError, invalid_state, not_found, permission_denied
from ..core.responses import ApiModel, Pagination, envelope, paginated, serialize
from ..hermes.chunking import chunk_text
from ..hermes.document_extraction import (
    MAX_FILE_BYTES,
    ExtractionRejected,
    extract_simulated_document,
)
from ..hermes.file_origin import analyze_origin
from ..hermes.scope_guard import is_instruction_like
from ..hermes.text import terms
from ..store.records import (
    ApprovalRequest,
    DocumentChunk,
    DocumentReference,
    DocumentVersion,
    KnowledgeEntry,
    RegulationRelation,
    utcnow,
)
from ._common import governed_view, readable_or_404
from .approvals import is_team_lead_of
from .knowledge_text import MAX_SECTIONS, KnowledgeSection, joined_text, save_sections

router = APIRouter(prefix="/knowledge", tags=["knowledge entries"])

KnowledgeType = Literal[
    "REGULATION",
    "POLICY",
    "STUDY",
    "SOP",
    "PLAYBOOK",
    "REPORT",
    "MEETING_MATERIAL",
    "CLOSE_OUT_NOTE",
    "LESSON_LEARNED",
    "TACIT_KNOWLEDGE",
    "DECISION_RECORD",
    "ARCHIVE",
    "REFERENCE",
    "OTHER",
]
LifecycleStatus = Literal["DRAFT", "IN_REVIEW", "PUBLISHED", "SUPERSEDED", "ARCHIVED"]
ClassificationCode = Literal["PUBLIC", "INTERNAL", "RESTRICTED", "CONFIDENTIAL"]
SharingScope = Literal["TEAM", "DIRECTORATE"]
ReviewState = Literal["OVERDUE", "DUE_SOON", "SCHEDULED"]

# Periodic review (meeting 2026-10-06, DEC-20261208-01). The 30-day warning window and the
# 5-year ceiling are PROPOSED values for the pilot; the review period itself is not fixed here.
REVIEW_DUE_SOON_DAYS = 30
REVIEW_MAX_AHEAD_DAYS = 5 * 366
COVER_NOTE_MAX_LENGTH = 300
_REVIEWABLE = frozenset({"DRAFT", "IN_REVIEW", "PUBLISHED"})


def review_state(entry: KnowledgeEntry, today: date) -> ReviewState | None:
    """Where an entry stands against its next review date; None when no date or not active."""
    due = entry.next_review_date
    if due is None or entry.lifecycle_status not in _REVIEWABLE:
        return None
    if due < today:
        return "OVERDUE"
    if due <= today + timedelta(days=REVIEW_DUE_SOON_DAYS):
        return "DUE_SOON"
    return "SCHEDULED"


def _check_review_date(ctx: AppContext, value: date) -> None:
    today = ctx.clock()
    if value <= today:
        raise invalid_state("Tanggal tinjau ulang harus setelah hari ini")
    if value > today + timedelta(days=REVIEW_MAX_AHEAD_DAYS):
        raise invalid_state("Tanggal tinjau ulang paling jauh lima tahun dari hari ini")


class KnowledgeCreate(ApiModel):
    title: str = Field(min_length=5, max_length=255)
    knowledge_type: KnowledgeType
    summary: str = Field(min_length=10, max_length=2000)
    classification_code: ClassificationCode
    sharing_scope: SharingScope = "TEAM"
    owner_team_id: UUID
    next_review_date: date | None = None
    tags: list[Annotated[str, Field(min_length=1, max_length=48)]] = Field(
        default_factory=list, max_length=20
    )
    metadata_only: bool = False
    sections: list[KnowledgeSection] = Field(default_factory=list, max_length=MAX_SECTIONS)

    @field_validator("tags", mode="after")
    @classmethod
    def _dedupe_tags(cls, value: list[str]) -> list[str]:
        return _dedupe(value)

    @model_validator(mode="after")
    def _short_cover_note(self) -> KnowledgeCreate:
        _check_cover_note(self.metadata_only, self.summary)
        if self.metadata_only and self.sections:
            raise ValueError("Dokumen yang hanya dicatat sampulnya tidak menyimpan isi")
        return self


def _check_cover_note(metadata_only: bool, summary: str) -> None:
    """A cover-only entry describes its cover, not its content (DEC-20261221-01)."""
    if metadata_only and len(summary) > COVER_NOTE_MAX_LENGTH:
        raise ValueError(
            f"Keterangan sampul paling banyak {COVER_NOTE_MAX_LENGTH} karakter; "
            "isi dokumen tidak disimpan"
        )


def _dedupe(value: list[str]) -> list[str]:
    """Duplicate tags are dropped; first occurrence wins, case-sensitive (ADR-015)."""
    return list(dict.fromkeys(value))


class KnowledgeUpdate(ApiModel):
    revision: int = Field(ge=1)
    title: str | None = Field(default=None, min_length=5, max_length=255)
    summary: str | None = Field(default=None, min_length=10, max_length=2000)
    classification_code: ClassificationCode | None = None
    sharing_scope: SharingScope | None = None
    tags: list[Annotated[str, Field(min_length=1, max_length=48)]] | None = Field(
        default=None, max_length=20
    )

    @field_validator("tags", mode="after")
    @classmethod
    def _dedupe_tags(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _dedupe(value)


class KnowledgeReviewSchedule(ApiModel):
    revision: int = Field(ge=1)
    next_review_date: date
    reviewed: bool = False


class KnowledgeSubmit(ApiModel):
    revision: int = Field(ge=1)
    note: str | None = Field(default=None, max_length=1000)


class ChunkPreviewRequest(ApiModel):
    document_label: str = Field(min_length=3, max_length=255)
    knowledge_type: KnowledgeType
    extracted_text: str = Field(min_length=20, max_length=100_000)
    max_words: int = Field(default=400, ge=50, le=800)


class ChunkDraftCreate(ChunkPreviewRequest):
    summary: str = Field(min_length=10, max_length=2000)
    classification_code: ClassificationCode
    sharing_scope: SharingScope = "TEAM"
    owner_team_id: UUID

    @field_validator("document_label")
    @classmethod
    def _simulated_title_only(cls, value: str) -> str:
        title = value.strip()
        if not title.upper().startswith("SIMULASI -"):
            raise ValueError("Nama bahan pengembangan harus diawali 'SIMULASI -'")
        return title


def _chunk_preview_payload(
    *, document_label: str, knowledge_type: str, extracted_text: str, max_words: int
) -> dict[str, Any]:
    chunks = chunk_text(
        extracted_text,
        knowledge_type,
        document_label=document_label,
        max_words=max_words,
    )
    return {
        "documentLabel": document_label,
        "knowledgeType": knowledge_type,
        "chunkCount": len(chunks),
        "totalWords": sum(chunk.word_count for chunk in chunks),
        "persisted": False,
        "chunks": [
            {
                "index": chunk.index,
                "sectionLabel": chunk.section_label,
                "content": chunk.content,
                "wordCount": chunk.word_count,
                "contentHash": chunk.content_hash,
            }
            for chunk in chunks
        ],
    }


def _view(ctx: AppContext, entry: KnowledgeEntry) -> dict[str, Any]:
    view = governed_view(ctx, entry, reviewState=review_state(entry, ctx.clock()))
    # Ids of other versions could point at an entry the reader may not see (BR-20); the detail
    # view names them only after an access check. The archiving person is shown by name.
    for key in ("replacesId", "supersededById", "archivedBy"):
        view.pop(key)
    return view


def _versions_view(
    ctx: AppContext, principal: Principal, entry: KnowledgeEntry
) -> dict[str, dict[str, Any] | None]:
    """The versions next to this one, each only when the reader may open it."""

    def reference(other: KnowledgeEntry | None) -> dict[str, Any] | None:
        if other is None or not ctx.authz.can_read(principal, other):
            return None
        return {
            "id": other.id,
            "title": other.title,
            "versionLabel": other.version_label,
            "lifecycleStatus": other.lifecycle_status,
        }

    def by_id(entry_id: UUID | None) -> KnowledgeEntry | None:
        return ctx.store.get_governed(KnowledgeEntry, entry_id) if entry_id else None

    return {
        "replaces": reference(by_id(entry.replaces_id)),
        "supersededBy": reference(by_id(entry.superseded_by_id)),
        "inProgress": reference(open_version(ctx, entry)),
    }


def open_version(ctx: AppContext, entry: KnowledgeEntry) -> KnowledgeEntry | None:
    """The new version of ``entry`` that is still being written or reviewed, if any."""
    return next(
        (
            other
            for other in ctx.store.list_governed(KnowledgeEntry, where={"replaces_id": entry.id})
            if other.lifecycle_status in {"DRAFT", "IN_REVIEW"} and other.deleted_at is None
        ),
        None,
    )


def _detail_view(ctx: AppContext, principal: Principal, entry: KnowledgeEntry) -> dict[str, Any]:
    """Entry with its documents and text, minus any document above the reader's clearance.

    A document may carry a higher classification than its entry; its metadata and chunks must
    not reach the reader through the entry (AUD-02).
    """
    view = _view(ctx, entry)
    docs = ctx.store.list_governed(
        DocumentReference, where={"knowledge_entry_id": entry.id, "deleted_at": None}
    )
    allowed = [
        d
        for d in docs
        if ctx.authz.classification_allowed(principal.clearance_code, d.classification_code)
    ]
    allowed_ids = {d.id for d in allowed}
    hidden_versions = {
        version.id
        for doc in docs
        if doc.id not in allowed_ids
        for version in ctx.store.versions_of(doc.id)
    }
    view["documents"] = [serialize(d, exclude=("deleted_at",)) for d in allowed]
    view["relations"] = _relations_view(ctx, principal, entry)
    view["versions"] = _versions_view(ctx, principal, entry)
    archiver = ctx.store.user(entry.archived_by) if entry.archived_by else None
    view["archivedByName"] = archiver.display_name if archiver else None
    # Defense in depth: a cover-only entry never shows text, even if a section slipped in.
    view["sections"] = (
        []
        if entry.metadata_only
        else [
            {"index": c.chunk_index, "sectionLabel": c.section_label, "content": c.content}
            for c in ctx.store.chunks_of_entry(entry.id)
            if c.document_version_id not in hidden_versions
        ]
    )
    return view


def check_draft_author(ctx: AppContext, principal: Principal, entry: KnowledgeEntry) -> None:
    """Ordinary staff change only the drafts they wrote (DEC-20261228-03, DEC-20261228-04).

    The team lead, the PIC, the Kasi MP and the Kasubdit PMP hold ``document:version``. They may
    also correct a colleague's draft, and keep the review date and the relations of an entry that
    is under review or published.
    """
    own_draft = entry.owner_user_id == principal.user_id and entry.lifecycle_status == "DRAFT"
    if own_draft or principal.has("document:version"):
        return
    ctx.store.audit_denial(
        actor_user_id=principal.user_id,
        action="ACCESS_DENIED",
        entity_type="knowledge_entry",
        entity_id=entry.id,
        detail={"reason": "not_draft_author"},
    )
    raise permission_denied("Anda hanya dapat mengubah draf yang Anda tulis sendiri")


def _check_target(
    ctx: AppContext, principal: Principal, team_id: UUID, classification: str
) -> None:
    if ctx.store.team(team_id) is None:
        raise ApiError(422, "VALIDATION_ERROR", "Tim pemilik tidak dikenal")
    if not ctx.authz.team_in_scope(principal, team_id):
        raise permission_denied("Anda hanya dapat membuat pengetahuan untuk tim Anda")
    if not ctx.authz.classification_allowed(principal.clearance_code, classification):
        raise permission_denied("Klasifikasi melebihi batas akses informasi Anda")


@router.get("")
def list_knowledge(
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("knowledge:read", resource="knowledge"))],
    pagination: Annotated[Pagination, Depends()],
    q: Annotated[str | None, Query(max_length=200)] = None,
    status: Annotated[LifecycleStatus | None, Query()] = None,
    knowledge_type: Annotated[KnowledgeType | None, Query(alias="type")] = None,
    team_code: Annotated[str | None, Query(alias="teamCode", max_length=32)] = None,
    review: Annotated[Literal["ATTENTION"] | ReviewState | None, Query()] = None,
) -> dict[str, Any]:
    items = ctx.authz.list_readable(principal, KnowledgeEntry)
    if q:
        needle = q.lower()
        items = [e for e in items if needle in f"{e.title} {e.summary}".lower()]
    if status:
        items = [e for e in items if e.lifecycle_status == status]
    else:  # replaced and archived entries are history: listed only when asked for
        items = [e for e in items if e.lifecycle_status in _REVIEWABLE]
    if knowledge_type:
        items = [e for e in items if e.knowledge_type == knowledge_type]
    if team_code:
        items = [e for e in items if ctx.store.team_code(e.owner_team_id) == team_code]
    if review:
        wanted = {"OVERDUE", "DUE_SOON"} if review == "ATTENTION" else {review}
        today = ctx.clock()
        items = [e for e in items if review_state(e, today) in wanted]
    items.sort(key=lambda e: e.updated_at, reverse=True)
    page, meta = paginated(items, pagination)
    return envelope([_view(ctx, e) for e in page], **meta)


@router.post("/chunk-preview")
def preview_chunks(
    body: ChunkPreviewRequest,
    ctx: Ctx,
    principal: Annotated[
        Principal, Depends(require("knowledge:review", resource="knowledge_chunk_preview"))
    ],
) -> dict[str, Any]:
    """Preview deterministic text sections without persisting source text or chunks."""
    del ctx, principal
    return envelope(
        _chunk_preview_payload(
            document_label=body.document_label,
            knowledge_type=body.knowledge_type,
            extracted_text=body.extracted_text,
            max_words=body.max_words,
        ),
        previewMode=True,
    )


@router.post("/extract-preview")
async def extract_preview(
    ctx: Ctx,
    principal: Annotated[
        Principal, Depends(require("knowledge:review", resource="knowledge_extract_preview"))
    ],
    document_label: Annotated[str, Form(alias="documentLabel", min_length=3, max_length=255)],
    knowledge_type: Annotated[KnowledgeType, Form(alias="knowledgeType")],
    source_file: Annotated[UploadFile, File(alias="sourceFile")],
    max_words: Annotated[int, Form(alias="maxWords", ge=50, le=800)] = 400,
) -> dict[str, Any]:
    """Extract and chunk a bounded simulated file entirely in memory."""
    if not document_label.strip().upper().startswith("SIMULASI -"):
        raise ApiError(422, "SIMULATED_FILE_REQUIRED", "Nama bahan harus diawali 'SIMULASI -'")
    source_filename = source_file.filename or ""
    source_content_type = source_file.content_type
    payload = await source_file.read(MAX_FILE_BYTES + 1)
    await source_file.close()
    try:
        extracted = extract_simulated_document(
            filename=source_filename,
            content_type=source_content_type,
            payload=payload,
        )
        if is_instruction_like(extracted.text):
            raise ExtractionRejected(
                "Isi berkas memerlukan pemeriksaan keamanan oleh petugas berwenang",
                extraction_status="QUARANTINED",
                reason_code="PROMPT_INJECTION_SUSPECTED",
            )
    except ExtractionRejected as exc:
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="EXTRACT_PREVIEW_REJECTED",
            entity_type="simulated_document",
            detail={
                "extractionStatus": exc.extraction_status,
                "reasonCode": exc.reason_code,
                "sizeBytes": len(payload),
            },
        )
        raise ApiError(
            422,
            "UNSAFE_SIMULATED_FILE",
            str(exc),
            {
                "extractionStatus": exc.extraction_status,
                "reasonCode": exc.reason_code,
                "persisted": False,
            },
        ) from None

    result = _chunk_preview_payload(
        document_label=document_label.strip(),
        knowledge_type=knowledge_type,
        extracted_text=extracted.text,
        max_words=max_words,
    )
    result["extractedText"] = extracted.text
    origin = analyze_origin(extracted.extension, payload, extracted.text)
    result["extraction"] = {
        "format": extracted.extension.removeprefix(".").upper(),
        "sizeBytes": extracted.size_bytes,
        "checksum": extracted.checksum_sha256,
        "pageCount": extracted.page_count,
        "paragraphCount": extracted.paragraph_count,
        "sheetCount": extracted.sheet_count,
        "status": "EXTRACTED",
        "nextStep": "HUMAN_REVIEW",
        "statusHistory": ["PENDING", "EXTRACTED"],
        "persisted": False,
        "fileOrigin": origin.as_dict(),
    }
    ctx.store.audit(
        actor_user_id=principal.user_id,
        action="EXTRACT_PREVIEW",
        entity_type="simulated_document",
        detail={
            "format": extracted.extension.removeprefix("."),
            "sizeBytes": extracted.size_bytes,
            "extractedCharacters": len(extracted.text),
            "chunkCount": result["chunkCount"],
            "extractionStatus": "EXTRACTED",
            "thirdPartyTools": list(origin.third_party_tools),
        },
    )
    return envelope(result, previewMode=True)


def _reject_duplicate_content(ctx: AppContext, principal: Principal, checksum: str) -> None:
    """Stop the same text from being registered twice (meeting 2026-10-06: bulk uploads must not
    create redundant entries). Archived entries do not count. The existing title is named only
    when the caller may read it, so the refusal never reveals a document above their access.
    """
    entries = {e.id: e for e in ctx.store.list_governed(KnowledgeEntry)}
    for doc in ctx.store.list_governed(DocumentReference, where={"deleted_at": None}):
        entry = entries.get(doc.knowledge_entry_id) if doc.knowledge_entry_id else None
        if entry is None or entry.lifecycle_status == "ARCHIVED" or entry.deleted_at is not None:
            continue
        if not any(v.checksum_sha256 == checksum for v in ctx.store.versions_of(doc.id)):
            continue
        readable = ctx.authz.can_read(principal, entry)
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="KNOWLEDGE_DRAFT_DUPLICATE",
            entity_type="knowledge_entry",
            entity_id=entry.id if readable else None,
            detail={"readable": readable},
        )
        raise ApiError(
            409,
            "DUPLICATE_CONTENT",
            f'Isi yang sama sudah terdaftar sebagai "{entry.title}". Perbarui entri itu '
            "daripada membuat entri baru."
            if readable
            else "Isi yang sama sudah terdaftar di SUNOVATE. Hubungi pengelola pengetahuan.",
            {"existingId": str(entry.id)} if readable else None,
        )


def reject_instruction_like(ctx: AppContext, principal: Principal, text: str) -> None:
    """Refuse text that reads like an order to an AI; nothing is stored."""
    if not is_instruction_like(text):
        return
    ctx.store.audit(
        actor_user_id=principal.user_id,
        action="KNOWLEDGE_DRAFT_QUARANTINED",
        entity_type="simulated_document",
        detail={
            "extractionStatus": "QUARANTINED",
            "reasonCode": "PROMPT_INJECTION_SUSPECTED",
        },
    )
    raise ApiError(
        422,
        "DOCUMENT_REQUIRES_SECURITY_REVIEW",
        "Isi bahan memerlukan pemeriksaan keamanan oleh petugas berwenang",
        {
            "extractionStatus": "QUARANTINED",
            "reasonCode": "PROMPT_INJECTION_SUSPECTED",
            "persisted": False,
        },
    )


@router.post("/chunk-drafts", status_code=201)
def create_chunk_draft(
    body: ChunkDraftCreate,
    ctx: Ctx,
    principal: Annotated[
        Principal,
        Depends(
            require(
                "knowledge:review",
                "knowledge:create",
                "document:create",
                "document:version",
                resource="knowledge_chunk_draft",
            )
        ),
    ],
) -> dict[str, Any]:
    """Persist a reviewed SIMULATED_DATA preview as a non-retrievable draft."""
    _check_target(ctx, principal, body.owner_team_id, body.classification_code)
    reject_instruction_like(ctx, principal, body.extracted_text)
    chunks = chunk_text(
        body.extracted_text,
        body.knowledge_type,
        document_label=body.document_label,
        max_words=body.max_words,
    )
    checksum = sha256(body.extracted_text.encode("utf-8")).hexdigest()
    _reject_duplicate_content(ctx, principal, checksum)
    entry = KnowledgeEntry(
        title=body.document_label,
        knowledge_type=body.knowledge_type,
        summary=body.summary,
        classification_code=body.classification_code,
        sharing_scope=body.sharing_scope,
        owner_team_id=body.owner_team_id,
        owner_user_id=principal.user_id,
        created_by=principal.user_id,
        updated_by=principal.user_id,
        source_note="Data contoh - draf hasil pemeriksaan pembagian isi",
        tags=["simulasi", "hasil-pemeriksaan"],
    )
    document = DocumentReference(
        knowledge_entry_id=entry.id,
        title=body.document_label,
        provider_location=f"local://simulated/chunk-drafts/{entry.id}.txt",
        mime_type="text/plain",
        owner_team_id=body.owner_team_id,
        classification_code=body.classification_code,
        owner_user_id=principal.user_id,
        created_by=principal.user_id,
        updated_by=principal.user_id,
    )
    version = DocumentVersion(
        document_reference_id=document.id,
        version_label="v0.1",
        checksum_sha256=checksum,
        size_bytes=len(body.extracted_text.encode("utf-8")),
        provider_location=document.provider_location,
        extraction_status="EXTRACTED",
        created_by=principal.user_id,
    )
    stored_chunks = [
        DocumentChunk(
            document_version_id=version.id,
            knowledge_entry_id=entry.id,
            chunk_index=chunk.index,
            section_label=chunk.section_label,
            content=chunk.content,
        )
        for chunk in chunks
    ]
    with ctx.store.transaction():
        ctx.store.insert(entry)
        ctx.store.insert(document)
        ctx.store.insert(version)
        for chunk in stored_chunks:
            ctx.store.insert(chunk)
        ctx.store.update_revisioned(
            DocumentReference,
            document.id,
            expected_revision=1,
            changes={"current_version_id": version.id},
            actor_id=principal.user_id,
        )
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="CREATE",
            entity_type="knowledge_entry",
            entity_id=entry.id,
            detail={
                "source": "reviewed_chunk_preview",
                "chunkCount": len(stored_chunks),
                "documentReferenceId": str(document.id),
                "documentVersionId": str(version.id),
            },
        )
    return envelope(_detail_view(ctx, principal, entry), persisted=True)


@router.get("/drafts/search")
def search_drafts(
    ctx: Ctx,
    principal: Annotated[
        Principal, Depends(require("knowledge:read", resource="knowledge_draft_search"))
    ],
    pagination: Annotated[Pagination, Depends()],
    q: Annotated[str | None, Query(min_length=2, max_length=200)] = None,
    team_code: Annotated[str | None, Query(alias="teamCode", max_length=32)] = None,
) -> dict[str, Any]:
    """Search drafts owned by the caller or reviewable within their authorized scope."""
    may_review = principal.has("knowledge:review")
    may_own = "knowledge_owner" in principal.role_codes
    if not (may_review or may_own):
        ctx.store.audit_denial(
            actor_user_id=principal.user_id,
            action="ACCESS_DENIED",
            entity_type="knowledge_draft_search",
            detail={"reason": "not_owner_or_reviewer"},
        )
        raise permission_denied("Pencarian draf hanya tersedia bagi pemilik dan pemeriksa")

    authorized_entries = ctx.authz.list_readable(
        principal, KnowledgeEntry, where={"lifecycle_status": "DRAFT"}
    )
    drafts = [
        entry
        for entry in authorized_entries
        if entry.owner_user_id == principal.user_id
        or (may_review and ctx.authz.team_in_scope(principal, entry.owner_team_id))
    ]
    if team_code:
        drafts = [e for e in drafts if ctx.store.team_code(e.owner_team_id) == team_code]

    query_terms = terms(q or "")
    draft_scope = ctx.authz.read_scope(principal, KnowledgeEntry)
    search_candidates = (
        ctx.store.text_search_candidates(
            [entry.id for entry in drafts],
            q,
            classification_codes=draft_scope.classification_codes,
        )
        if q
        else None
    )
    hits: list[dict[str, Any]] = []
    for entry in drafts:
        if search_candidates is not None and entry.id not in search_candidates.entry_ids:
            continue
        entry_terms = terms(f"{entry.title} {entry.summary}")
        best_section: str | None = None
        best_snippet = entry.summary
        best = len(query_terms & entry_terms) if query_terms else 0
        entry_chunks = (
            search_candidates.chunks_by_entry.get(entry.id, [])
            if search_candidates is not None
            else []
        )
        for chunk in entry_chunks:
            matched = len(query_terms & (entry_terms | terms(chunk.content))) if query_terms else 0
            if matched > best:
                best_section, best_snippet, best = chunk.section_label, chunk.content, matched
        if query_terms and best == 0:
            continue
        hits.append(
            {
                "knowledgeEntryId": entry.id,
                "title": entry.title,
                "knowledgeType": entry.knowledge_type,
                "ownerTeamCode": ctx.store.team_code(entry.owner_team_id),
                "classificationCode": entry.classification_code,
                "sectionLabel": best_section,
                "snippet": best_snippet[:280],
                "score": round(best / max(len(query_terms), 1), 3) if query_terms else 0.0,
                "updatedAt": entry.updated_at,
                "accessReason": "OWNER" if entry.owner_user_id == principal.user_id else "REVIEWER",
            }
        )
    if query_terms:
        hits.sort(key=lambda hit: (-float(hit["score"]), str(hit["title"])))
    else:
        hits.sort(key=lambda hit: str(hit["updatedAt"]), reverse=True)

    ctx.store.audit(
        actor_user_id=principal.user_id,
        action="SEARCH",
        entity_type="knowledge_draft_search",
        detail={"queryLength": len(q or ""), "resultCount": len(hits)},
    )
    page, meta = paginated(hits, pagination)
    mode = "draft_postgres_fts" if q and ctx.data_backend == "postgres" else "draft_lexical"
    return envelope(page, **meta, mode=mode)


@router.get("/{entry_id}")
def get_knowledge(
    entry_id: UUID,
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("knowledge:read", resource="knowledge"))],
) -> dict[str, Any]:
    entry = readable_or_404(ctx, principal, KnowledgeEntry, entry_id, "Knowledge")
    return envelope(_detail_view(ctx, principal, entry))


@router.post("", status_code=201)
def create_knowledge(
    body: KnowledgeCreate,
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("knowledge:create", resource="knowledge"))],
) -> dict[str, Any]:
    _check_target(ctx, principal, body.owner_team_id, body.classification_code)
    if body.next_review_date is not None:
        _check_review_date(ctx, body.next_review_date)
    if body.sections:
        ctx.authz.require(principal, "document:create", resource="knowledge")
        reject_instruction_like(ctx, principal, joined_text(body.sections))
    entry = KnowledgeEntry(
        title=body.title,
        knowledge_type=body.knowledge_type,
        summary=body.summary,
        classification_code=body.classification_code,
        sharing_scope=body.sharing_scope,
        owner_team_id=body.owner_team_id,
        owner_user_id=principal.user_id,
        created_by=principal.user_id,
        updated_by=principal.user_id,
        tags=body.tags,
        next_review_date=body.next_review_date,
        metadata_only=body.metadata_only,
        data_origin="USER_ENTERED",
    )
    with ctx.store.transaction():
        ctx.store.insert(entry)
        if body.sections:
            save_sections(ctx, principal, entry, body.sections)
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="CREATE",
            entity_type="knowledge_entry",
            entity_id=entry.id,
            detail={"metadataOnly": True}
            if entry.metadata_only
            else {"sectionCount": len(body.sections)}
            if body.sections
            else None,
        )
    return envelope(_view(ctx, entry))


@router.patch("/{entry_id}")
def update_knowledge(
    entry_id: UUID,
    body: KnowledgeUpdate,
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("knowledge:update", resource="knowledge"))],
) -> dict[str, Any]:
    with ctx.store.transaction():
        entry = readable_or_404(ctx, principal, KnowledgeEntry, entry_id, "Knowledge")
        if not ctx.authz.can_write(principal, entry):
            ctx.authz.deny_write(principal, entry, "knowledge_entry")
        if entry.lifecycle_status != "DRAFT":
            raise invalid_state("Hanya pengetahuan berstatus draf yang dapat diubah")
        check_draft_author(ctx, principal, entry)
        if body.classification_code:
            _check_target(ctx, principal, entry.owner_team_id, body.classification_code)
        if body.summary is not None:
            try:
                _check_cover_note(entry.metadata_only, body.summary)
            except ValueError as exc:
                raise ApiError(422, "VALIDATION_ERROR", str(exc)) from exc
        # Explicit null means "unchanged" (ADR-015).
        changes = body.model_dump(exclude_unset=True, exclude_none=True, exclude={"revision"})
        updated = ctx.store.update_revisioned(
            KnowledgeEntry,
            entry.id,
            expected_revision=body.revision,
            changes=changes,
            actor_id=principal.user_id,
            expected_state={"lifecycle_status": "DRAFT"},
        )
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="UPDATE",
            entity_type="knowledge_entry",
            entity_id=updated.id,
            detail={"fields": sorted(changes)},
        )
    return envelope(_view(ctx, updated))


@router.post("/{entry_id}/review-schedule")
def schedule_review(
    entry_id: UUID,
    body: KnowledgeReviewSchedule,
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("knowledge:update", resource="knowledge"))],
) -> dict[str, Any]:
    """Set the next review date; with ``reviewed`` the owner also records that the review is done.

    Works on published entries too, because the date is scheduling metadata, not content: the
    text and classification of a published entry still change only through a new draft.
    """
    _check_review_date(ctx, body.next_review_date)
    with ctx.store.transaction():
        entry = readable_or_404(ctx, principal, KnowledgeEntry, entry_id, "Knowledge")
        if not ctx.authz.can_write(principal, entry):
            ctx.authz.deny_write(principal, entry, "knowledge_entry")
        if entry.lifecycle_status not in _REVIEWABLE:
            raise invalid_state("Pengetahuan yang sudah diganti atau diarsipkan tidak dijadwalkan")
        check_draft_author(ctx, principal, entry)
        previous = entry.next_review_date
        updated = ctx.store.update_revisioned(
            KnowledgeEntry,
            entry.id,
            expected_revision=body.revision,
            changes={"next_review_date": body.next_review_date},
            actor_id=principal.user_id,
            expected_state={"lifecycle_status": entry.lifecycle_status},
        )
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="REVIEW_CONFIRMED" if body.reviewed else "SCHEDULE_REVIEW",
            entity_type="knowledge_entry",
            entity_id=updated.id,
            detail={
                "previousReviewDate": previous.isoformat() if previous else None,
                "nextReviewDate": body.next_review_date.isoformat(),
            },
        )
    return envelope(_view(ctx, updated))


class KnowledgeDownloadPolicy(ApiModel):
    revision: int = Field(ge=1)
    download_allowed: bool


@router.post("/{entry_id}/download-policy")
def set_download_policy(
    entry_id: UUID,
    body: KnowledgeDownloadPolicy,
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("approval:decide", resource="knowledge"))],
) -> dict[str, Any]:
    """Mark whether readers may take the text out as a file (mentor, DEC-20261223-02).

    The owner team's lead decides; the Kasi MP or the Kasubdit PMP may too. Like the review date
    this is not content, so it also works on a published entry. It never changes who may read.
    """
    with ctx.store.transaction():
        entry = readable_or_404(ctx, principal, KnowledgeEntry, entry_id, "Knowledge")
        may_set = is_team_lead_of(principal, entry.owner_team_id) or principal.has(
            "knowledge:publish"
        )
        if not may_set or not ctx.authz.can_write(principal, entry):
            ctx.authz.deny_write(principal, entry, "knowledge_entry")
        if entry.lifecycle_status not in _REVIEWABLE:
            raise invalid_state("Pengetahuan yang sudah diganti atau diarsipkan tidak dapat diubah")
        updated = ctx.store.update_revisioned(
            KnowledgeEntry,
            entry.id,
            expected_revision=body.revision,
            changes={"download_allowed": body.download_allowed},
            actor_id=principal.user_id,
            expected_state={"lifecycle_status": entry.lifecycle_status},
        )
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="SET_DOWNLOAD_POLICY",
            entity_type="knowledge_entry",
            entity_id=updated.id,
            detail={"downloadAllowed": body.download_allowed},
        )
    return envelope(_view(ctx, updated))


RelationType = Literal["AMENDS", "REVOKES", "IMPLEMENTS", "REFERENCES", "SUPERSEDES"]
_RELATABLE = frozenset({"DRAFT", "IN_REVIEW", "PUBLISHED"})


class KnowledgeRelationCreate(ApiModel):
    target_entry_id: UUID
    relation_type: RelationType
    scope_text: Annotated[str, Field(min_length=1, max_length=255)] | None = None
    note: Annotated[str, Field(min_length=1, max_length=500)] | None = None


def _relations_view(
    ctx: AppContext, principal: Principal, entry: KnowledgeEntry
) -> list[dict[str, Any]]:
    """Relations of ``entry`` whose other side the principal may read (DEC-20261221-02).

    A relation to an unreadable entry is left out entirely, so neither its title nor its
    existence leaks (BR-20).
    """
    items: list[dict[str, Any]] = []
    for relation in ctx.store.regulation_relations(entry.id):
        outgoing = relation.source_entry_id == entry.id
        other_id = relation.target_entry_id if outgoing else relation.source_entry_id
        other = ctx.store.get_governed(KnowledgeEntry, other_id)
        if other is None or not ctx.authz.can_read(principal, other):
            continue
        items.append(
            {
                "id": relation.id,
                "relationType": relation.relation_type,
                "direction": "OUTGOING" if outgoing else "INCOMING",
                "scopeText": relation.scope_text,
                "note": relation.note,
                "entry": {
                    "id": other.id,
                    "title": other.title,
                    "knowledgeType": other.knowledge_type,
                    "lifecycleStatus": other.lifecycle_status,
                },
            }
        )
    return items


def _writable_source(ctx: AppContext, principal: Principal, entry_id: UUID) -> KnowledgeEntry:
    entry = readable_or_404(ctx, principal, KnowledgeEntry, entry_id, "Knowledge")
    if not ctx.authz.can_write(principal, entry):
        ctx.authz.deny_write(principal, entry, "knowledge_entry")
    if entry.lifecycle_status not in _RELATABLE:
        raise invalid_state(
            "Pengetahuan yang sudah diganti atau diarsipkan tidak diberi keterkaitan"
        )
    check_draft_author(ctx, principal, entry)
    return entry


@router.post("/{entry_id}/relations", status_code=201)
def add_relation(
    entry_id: UUID,
    body: KnowledgeRelationCreate,
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("knowledge:update", resource="knowledge"))],
) -> dict[str, Any]:
    """Record that this entry amends, revokes, implements, refers to or replaces another.

    Only the source entry's team writes the relation; the target must be readable. The relation
    is information for readers: it never changes the lifecycle or legal status of either entry
    (BR-40, BR-42).
    """
    if body.target_entry_id == entry_id:
        raise ApiError(
            422, "VALIDATION_ERROR", "Pengetahuan tidak dapat dikaitkan ke dirinya sendiri"
        )
    with ctx.store.transaction():
        entry = _writable_source(ctx, principal, entry_id)
        readable_or_404(ctx, principal, KnowledgeEntry, body.target_entry_id, "Knowledge")
        relation = RegulationRelation(
            source_entry_id=entry.id,
            target_entry_id=body.target_entry_id,
            relation_type=body.relation_type,
            scope_text=body.scope_text,
            note=body.note,
            created_by=principal.user_id,
            data_origin="USER_ENTERED",
        )
        if not ctx.store.add_regulation_relation(relation):
            raise ApiError(409, "RELATION_EXISTS", "Keterkaitan yang sama sudah tercatat")
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="RELATION_ADD",
            entity_type="knowledge_entry",
            entity_id=entry.id,
            detail={
                "relationId": str(relation.id),
                "targetEntryId": str(body.target_entry_id),
                "relationType": body.relation_type,
                "scopeText": body.scope_text,
            },
        )
    return envelope(_relations_view(ctx, principal, entry))


@router.delete("/{entry_id}/relations/{relation_id}")
def remove_relation(
    entry_id: UUID,
    relation_id: UUID,
    ctx: Ctx,
    principal: Annotated[Principal, Depends(require("knowledge:update", resource="knowledge"))],
) -> dict[str, Any]:
    """Remove a relation recorded on this entry; the audit log keeps what was removed."""
    with ctx.store.transaction():
        entry = _writable_source(ctx, principal, entry_id)
        owned = {
            r.id for r in ctx.store.regulation_relations(entry.id) if r.source_entry_id == entry.id
        }
        if relation_id not in owned:
            raise not_found("Keterkaitan")
        removed = ctx.store.remove_regulation_relation(relation_id)
        if removed is None:
            raise not_found("Keterkaitan")
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="RELATION_REMOVE",
            entity_type="knowledge_entry",
            entity_id=entry.id,
            detail={
                "relationId": str(removed.id),
                "targetEntryId": str(removed.target_entry_id),
                "relationType": removed.relation_type,
                "scopeText": removed.scope_text,
            },
        )
    return envelope(_relations_view(ctx, principal, entry))


@router.post("/{entry_id}/submit")
def submit_knowledge(
    entry_id: UUID,
    body: KnowledgeSubmit,
    ctx: Ctx,
    principal: Annotated[
        Principal,
        Depends(require("knowledge:submit", "approval:request", resource="knowledge")),
    ],
) -> dict[str, Any]:
    with ctx.store.transaction():
        entry = readable_or_404(ctx, principal, KnowledgeEntry, entry_id, "Knowledge")
        if not ctx.authz.can_write(principal, entry):
            ctx.authz.deny_write(principal, entry, "knowledge_entry")
        if entry.lifecycle_status != "DRAFT":
            raise invalid_state("Hanya pengetahuan berstatus draf yang dapat diajukan")
        check_draft_author(ctx, principal, entry)
        updated = ctx.store.update_revisioned(
            KnowledgeEntry,
            entry.id,
            expected_revision=body.revision,
            changes={"lifecycle_status": "IN_REVIEW"},
            actor_id=principal.user_id,
            expected_state={"lifecycle_status": "DRAFT"},
        )
        # A lead who submits their team's entry has approved it by doing so; the Kasi MP or the
        # Kasubdit PMP still gives the second approval (DEC-20261223-01).
        by_lead = is_team_lead_of(principal, updated.owner_team_id)
        request = ApprovalRequest(
            request_type="KNOWLEDGE_PUBLICATION",
            target_entity_type="knowledge_entry",
            target_entity_id=updated.id,
            requested_by=principal.user_id,
            owner_team_id=updated.owner_team_id,
            owner_user_id=principal.user_id,
            classification_code=updated.classification_code,
            created_by=principal.user_id,
            lead_approved_by=principal.user_id if by_lead else None,
            lead_approved_at=utcnow() if by_lead else None,
            payload={"knowledgeRevision": updated.revision, "note": body.note},
            data_origin="USER_ENTERED",
        )
        ctx.store.insert(request)
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="SUBMIT",
            entity_type="knowledge_entry",
            entity_id=updated.id,
            detail={"approvalRequestId": str(request.id)},
        )
    return envelope({"knowledge": _view(ctx, updated), "approvalRequestId": request.id})
