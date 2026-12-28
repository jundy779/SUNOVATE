"""Approval requests and human decisions.

Separation of duties: a requester can never decide their own request (BR-06).
A publication needs two approvals (DEC-20261223-01): first the owner team's lead
(``knowledge:endorse``), then the Kasi MP or the Kasubdit PMP (``knowledge:publish``).
Archiving a published entry needs the same two people (DEC-20261228-05): the lead asks for it,
which is the first approval, then the Kasi MP or the Kasubdit PMP decides (``knowledge:archive``).
HERMES_WRITE_ACTION approval records the decision only; execution is NOT implemented.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import Field

from ..authz.dependencies import Ctx, CurrentPrincipal
from ..authz.principal import Principal
from ..context import AppContext
from ..core.errors import ApiError, invalid_state, not_found, permission_denied
from ..core.responses import ApiModel, Pagination, envelope, paginated
from ..store.records import ApprovalRequest, KnowledgeEntry, utcnow
from ._common import governed_view

router = APIRouter(prefix="/approvals", tags=["approvals"])

PUBLICATION = "KNOWLEDGE_PUBLICATION"
ARCHIVING = "KNOWLEDGE_ARCHIVE"
# Permission of the second approver, per request type that needs two approvals.
_SECOND_APPROVAL = {PUBLICATION: "knowledge:publish", ARCHIVING: "knowledge:archive"}


def approval_stage(request: ApprovalRequest) -> str | None:
    """Whose approval a pending publication or archiving waits for; None for anything else."""
    if request.request_type not in _SECOND_APPROVAL or request.status != "PENDING":
        return None
    return "TEAM_LEAD" if request.lead_approved_by is None else "KNOWLEDGE_MANAGEMENT"


def is_team_lead_of(principal: Principal, team_id: UUID) -> bool:
    """A lead approves for their own team only, whatever wider scope they may hold."""
    return principal.has("knowledge:endorse") and team_id in principal.team_ids


def can_approve(principal: Principal, request: ApprovalRequest) -> bool:
    """Whether this person gives the approval the request is waiting for."""
    if request.status != "PENDING" or request.requested_by == principal.user_id:
        return False
    if not principal.has("approval:decide"):
        return False
    stage = approval_stage(request)
    if stage == "TEAM_LEAD":
        return is_team_lead_of(principal, request.owner_team_id)
    if stage == "KNOWLEDGE_MANAGEMENT":
        return (
            principal.has(_SECOND_APPROVAL[request.request_type])
            and request.lead_approved_by != principal.user_id
        )
    return True


def awaits(principal: Principal, request: ApprovalRequest) -> bool:
    """Whether the request belongs on this person's to-do list.

    A reviewer cannot approve a publication but examines it, and may return it, before the lead.
    """
    if can_approve(principal, request):
        return True
    return (
        approval_stage(request) == "TEAM_LEAD"
        and request.requested_by != principal.user_id
        and principal.has("approval:decide")
        and not principal.has("knowledge:endorse")
        and not principal.has("knowledge:publish")
    )


class DecisionRequest(ApiModel):
    decision: Literal["APPROVE", "REJECT"]
    revision: int = Field(ge=1)
    reason: str = Field(min_length=3, max_length=1000)


def _view(ctx: AppContext, request: ApprovalRequest, principal: Principal) -> dict[str, Any]:
    requester = ctx.store.user(request.requested_by)
    target = (
        ctx.store.get_governed(KnowledgeEntry, request.target_entity_id)
        if request.request_type in _SECOND_APPROVAL and request.target_entity_id
        else None
    )
    target_title = None
    target_status = None
    if target is not None and ctx.authz.can_read(principal, target):
        target_title = target.title
        target_status = target.lifecycle_status
    lead = ctx.store.user(request.lead_approved_by) if request.lead_approved_by else None
    decider = ctx.store.user(request.decided_by) if request.decided_by else None
    return governed_view(
        ctx,
        request,
        executionImplemented=False,
        stage=approval_stage(request),
        canApprove=can_approve(principal, request),
        leadApprovedByName=lead.display_name if lead else None,
        decidedByName=decider.display_name if decider else None,
        requestedByName=requester.display_name if requester else None,
        targetTitle=target_title,
        targetLifecycleStatus=target_status,
    )


@router.get("")
def list_approvals(
    ctx: Ctx,
    principal: CurrentPrincipal,
    pagination: Annotated[Pagination, Depends()],
    status: Annotated[str | None, Query(pattern="^(PENDING|APPROVED|REJECTED|CANCELLED)$")] = None,
    request_type: Annotated[list[str] | None, Query(alias="requestType", max_length=8)] = None,
    team_code: Annotated[str | None, Query(alias="teamCode", max_length=32)] = None,
) -> dict[str, Any]:
    if not (principal.has("approval:decide") or principal.has("approval:request")):
        ctx.authz.require(principal, "approval:request", resource="approval_request")
    # No read scope: requesters see their own requests without can_read (design 6.3).
    items = [
        a
        for a in ctx.store.list_governed(ApprovalRequest)
        if (a.requested_by == principal.user_id and a.deleted_at is None)  # AUD-21
        or (principal.has("approval:decide") and ctx.authz.can_read(principal, a))
    ]
    if status:
        items = [item for item in items if item.status == status]
    if request_type:
        items = [item for item in items if item.request_type in request_type]
    if team_code:
        items = [item for item in items if ctx.store.team_code(item.owner_team_id) == team_code]
    items.sort(key=lambda a: a.created_at, reverse=True)
    page, meta = paginated(items, pagination)
    return envelope([_view(ctx, a, principal) for a in page], **meta)


def _check_stage(ctx: AppContext, principal: Principal, request: ApprovalRequest) -> None:
    """Raise unless this person may give the approval the publication is waiting for."""
    if can_approve(principal, request):
        return
    if approval_stage(request) == "TEAM_LEAD" and principal.has("knowledge:publish"):
        raise invalid_state("Permintaan ini menunggu persetujuan ketua tim pemilik terlebih dahulu")
    if principal.has("knowledge:endorse"):
        raise invalid_state("Persetujuan ketua tim sudah ada; menunggu Kasi MP atau Kasubdit PMP")
    ctx.authz.require(
        principal, _SECOND_APPROVAL[request.request_type], resource="knowledge_entry"
    )
    raise ApiError(
        403, "SEPARATION_OF_DUTIES", "Dua persetujuan harus diberikan oleh dua orang yang berbeda"
    )


def _replaced_entry(
    ctx: AppContext, principal: Principal, entry: KnowledgeEntry
) -> KnowledgeEntry | None:
    """The published entry that ``entry`` replaces; None when it is no longer published."""
    old = ctx.store.get_governed(KnowledgeEntry, entry.replaces_id) if entry.replaces_id else None
    if old is None or old.lifecycle_status != "PUBLISHED":
        return None
    if not ctx.authz.can_write(principal, old):
        raise permission_denied("Versi yang digantikan berada di luar cakupan akses Anda")
    return old


def _supersede(
    ctx: AppContext, principal: Principal, old: KnowledgeEntry, new: KnowledgeEntry
) -> None:
    """Retire the old version in the transaction that publishes the new one."""
    try:
        ctx.store.update_revisioned(
            KnowledgeEntry,
            old.id,
            expected_revision=old.revision,
            changes={"lifecycle_status": "SUPERSEDED", "superseded_by_id": new.id},
            actor_id=principal.user_id,
            expected_state={"lifecycle_status": "PUBLISHED"},
        )
    except ApiError as exc:
        if exc.code != "REVISION_CONFLICT":
            raise
        raise invalid_state("Versi lama baru saja berubah. Muat ulang lalu coba lagi") from exc
    ctx.store.audit(
        actor_user_id=principal.user_id,
        action="SUPERSEDE",
        entity_type="knowledge_entry",
        entity_id=old.id,
        detail={"supersededBy": str(new.id)},
    )
    pending = pending_archiving(ctx, old)
    if pending is not None:  # the old version is retired, so there is nothing left to decide
        ctx.store.update_revisioned(
            ApprovalRequest,
            pending.id,
            expected_revision=pending.revision,
            changes={"status": "CANCELLED", "decision_reason": "Sudah digantikan versi baru"},
            actor_id=principal.user_id,
            expected_state={"status": "PENDING"},
        )
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="CANCEL",
            entity_type="approval_request",
            entity_id=pending.id,
            detail={"requestType": pending.request_type, "reason": "superseded"},
        )


def pending_archiving(ctx: AppContext, entry: KnowledgeEntry) -> ApprovalRequest | None:
    """The open request to archive ``entry``, if any."""
    found = ctx.store.list_governed(
        ApprovalRequest,
        where={"request_type": ARCHIVING, "target_entity_id": entry.id, "status": "PENDING"},
    )
    return found[0] if found else None


def _archive(
    ctx: AppContext, principal: Principal, request: ApprovalRequest, entry: KnowledgeEntry
) -> None:
    """Withdraw the entry in the transaction that approves the request."""
    try:
        ctx.store.update_revisioned(
            KnowledgeEntry,
            entry.id,
            expected_revision=entry.revision,
            changes={
                "lifecycle_status": "ARCHIVED",
                "archived_at": utcnow(),
                "archived_by": principal.user_id,
                "archive_reason": request.lead_approval_reason,
            },
            actor_id=principal.user_id,
            expected_state={"lifecycle_status": "PUBLISHED"},
        )
    except ApiError as exc:
        if exc.code != "REVISION_CONFLICT":
            raise
        raise invalid_state("Pengetahuan ini baru saja berubah. Muat ulang lalu coba lagi") from exc
    ctx.store.audit(
        actor_user_id=principal.user_id,
        action="ARCHIVE",
        entity_type="knowledge_entry",
        entity_id=entry.id,
        detail={"previousStatus": "PUBLISHED", "approvalRequestId": str(request.id)},
    )


@router.post("/{approval_id}/decision")
def decide(
    approval_id: UUID, body: DecisionRequest, ctx: Ctx, principal: CurrentPrincipal
) -> dict[str, Any]:
    ctx.authz.require(principal, "approval:decide", resource="approval_request")
    with ctx.store.transaction():
        request = ctx.store.get_governed(ApprovalRequest, approval_id)
        if request is None or not ctx.authz.can_read(principal, request):
            raise not_found("Approval")
        if request.requested_by == principal.user_id:
            ctx.store.audit_denial(
                actor_user_id=principal.user_id,
                action="ACCESS_DENIED",
                entity_type="approval_request",
                entity_id=request.id,
                detail={"reason": "separation_of_duties"},
            )
            raise ApiError(
                403, "SEPARATION_OF_DUTIES", "Pengaju tidak dapat memutuskan permintaannya sendiri"
            )
        if request.status != "PENDING":
            raise invalid_state("Permintaan persetujuan sudah diputuskan atau tidak aktif")
        approve = body.decision == "APPROVE"
        entry: KnowledgeEntry | None = None
        if request.request_type in _SECOND_APPROVAL:
            archiving = request.request_type == ARCHIVING
            # A reviewer may return a publication; keeping an entry in force is for the approver.
            if approve or archiving:
                _check_stage(ctx, principal, request)
            entry = (
                ctx.store.get_governed(KnowledgeEntry, request.target_entity_id)
                if request.target_entity_id
                else None
            )
            expected = "PUBLISHED" if archiving else "IN_REVIEW"
            if entry is None or entry.lifecycle_status != expected:
                raise invalid_state(
                    "Pengetahuan yang dituju sudah tidak terbit"
                    if archiving
                    else "Pengetahuan yang dituju tidak sedang diperiksa"
                )
            if not ctx.authz.can_write(principal, entry):
                raise permission_denied("Pengetahuan yang dituju berada di luar cakupan akses Anda")
        replaced = _replaced_entry(ctx, principal, entry) if approve and entry else None
        if approve and approval_stage(request) == "TEAM_LEAD":
            # First approval: the request stays pending and the entry stays in review.
            endorsed = ctx.store.update_revisioned(
                ApprovalRequest,
                request.id,
                expected_revision=body.revision,
                changes={
                    "lead_approved_by": principal.user_id,
                    "lead_approved_at": utcnow(),
                    "lead_approval_reason": body.reason,
                },
                actor_id=principal.user_id,
                expected_state={"status": "PENDING", "lead_approved_by": None},
            )
            ctx.store.audit(
                actor_user_id=principal.user_id,
                action="APPROVE",
                entity_type="approval_request",
                entity_id=endorsed.id,
                detail={"requestType": endorsed.request_type, "stage": "TEAM_LEAD"},
            )
            return envelope(_view(ctx, endorsed, principal))
        # (1) The decision itself, guarded by the client's approval revision.
        decided = ctx.store.update_revisioned(
            ApprovalRequest,
            request.id,
            expected_revision=body.revision,
            changes={
                "status": "APPROVED" if approve else "REJECTED",
                "decided_by": principal.user_id,
                "decided_at": utcnow(),
                "decision_reason": body.reason,
            },
            actor_id=principal.user_id,
            expected_state={"status": "PENDING"},
        )
        # (2) The knowledge target, in the same transaction.
        if entry is not None and decided.request_type == ARCHIVING:
            if approve:
                _archive(ctx, principal, decided, entry)
        elif entry is not None:
            try:
                ctx.store.update_revisioned(
                    KnowledgeEntry,
                    entry.id,
                    expected_revision=entry.revision,
                    changes={
                        "lifecycle_status": "PUBLISHED" if approve else "DRAFT",
                        "published_at": utcnow() if approve else entry.published_at,
                    },
                    actor_id=principal.user_id,
                    expected_state={"lifecycle_status": "IN_REVIEW"},
                )
            except ApiError as exc:
                if exc.code != "REVISION_CONFLICT":
                    raise
                # Never leak the knowledge revision as if it were the approval revision.
                raise invalid_state("Pengetahuan yang dituju tidak sedang diperiksa") from exc
            if replaced is not None:
                _supersede(ctx, principal, replaced, entry)
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="APPROVE" if approve else "REJECT",
            entity_type="approval_request",
            entity_id=decided.id,
            detail=(
                {"requestType": decided.request_type, "stage": "KNOWLEDGE_MANAGEMENT"}
                if approve and decided.request_type in _SECOND_APPROVAL
                else {"requestType": decided.request_type}
            ),
        )
    return envelope(_view(ctx, decided, principal))
