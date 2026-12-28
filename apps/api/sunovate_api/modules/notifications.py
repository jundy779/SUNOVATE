"""In-app notifications for the signed-in user (DEC-20261221-03).

Computed on every request from records the caller may read, so a notification disappears by
itself once the work is done and nothing is stored or sent elsewhere. Only the caller's own items
count: work assigned to them, knowledge whose review date they keep, publication
requests awaiting their decision, and recent decisions on their own requests.
"""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from fastapi import APIRouter

from ..authz.dependencies import Ctx, CurrentPrincipal
from ..authz.principal import Principal
from ..context import AppContext
from ..domain import deadline_state
from ..store.records import ApprovalRequest, FollowUp, KnowledgeEntry, Task
from .approvals import ARCHIVING, awaits, is_team_lead_of
from .knowledge import review_state

router = APIRouter(tags=["notifications"])

RESULT_WINDOW_DAYS = 14
_SEVERITY_ORDER = {"RISK": 0, "WARNING": 1, "INFO": 2}
_DEADLINE_SEVERITY = {"OVERDUE": "RISK", "DUE_TODAY": "WARNING", "DUE_SOON": "INFO"}
_DEADLINE_TEXT = {
    "OVERDUE": "Terlambat",
    "DUE_TODAY": "Jatuh tempo hari ini",
    "DUE_SOON": "Jatuh tempo dekat",
}


# (archiving, approved) -> text
_RESULT_TEXT = {
    (False, True): "Disetujui dan terbit",
    (False, False): "Dikembalikan pemeriksa",
    (True, True): "Disetujui dan diarsipkan",
    (True, False): "Arsip tidak disetujui",
}


def _deadline_items(ctx: AppContext, principal: Principal) -> list[dict[str, Any]]:
    today, soon = ctx.clock(), ctx.settings.deadline_due_soon_days
    items: list[dict[str, Any]] = []
    tasks = [
        t
        for t in ctx.authz.list_readable(principal, Task)
        if t.assignee_user_id == principal.user_id
    ]
    follow_ups = (
        [
            f
            for f in ctx.authz.list_readable(principal, FollowUp)
            if f.owner_user_id == principal.user_id
        ]
        if principal.has("pending:read")
        else []
    )
    for kind, label, records in (
        ("TASK", "Tugas", tasks),
        ("FOLLOW_UP", "Tindak lanjut", follow_ups),
    ):
        for record in records:
            state = deadline_state(record.due_date, record.status, today, soon)
            if state not in _DEADLINE_SEVERITY:
                continue
            items.append(
                {
                    "key": f"{kind}:{record.id}:{state}",
                    "type": "DEADLINE",
                    "severity": _DEADLINE_SEVERITY[state],
                    "title": f"{label}: {record.title}",
                    "detail": _DEADLINE_TEXT[state],
                    "date": record.due_date.isoformat() if record.due_date else None,
                    "href": "/work-monitoring",
                }
            )
    return items


def _keeps_review_date(ctx: AppContext, principal: Principal, entry: KnowledgeEntry) -> bool:
    """Whether the reminder goes to this person: someone who can act on it (DEC-20261228-04).

    That is the owner, or the team lead when the owner is ordinary staff who wrote the draft but
    may not keep the review date of the published entry.
    """
    if entry.owner_user_id == principal.user_id:
        return principal.has("document:version") or entry.lifecycle_status == "DRAFT"
    if entry.lifecycle_status == "DRAFT" or not is_team_lead_of(principal, entry.owner_team_id):
        return False
    owner = ctx.store.principal_facts(entry.owner_user_id) if entry.owner_user_id else None
    return owner is None or "document:version" not in owner.permission_codes


def _review_items(ctx: AppContext, principal: Principal) -> list[dict[str, Any]]:
    if not principal.has("knowledge:read"):
        return []
    today = ctx.clock()
    items: list[dict[str, Any]] = []
    for entry in ctx.authz.list_readable(principal, KnowledgeEntry):
        state = review_state(entry, today)
        if state not in {"OVERDUE", "DUE_SOON"} or not _keeps_review_date(ctx, principal, entry):
            continue
        items.append(
            {
                "key": f"KNOWLEDGE_REVIEW:{entry.id}:{state}",
                "type": "KNOWLEDGE_REVIEW",
                "severity": "WARNING" if state == "OVERDUE" else "INFO",
                "title": entry.title,
                "detail": "Lewat jadwal tinjau" if state == "OVERDUE" else "Segera ditinjau",
                "date": entry.next_review_date.isoformat() if entry.next_review_date else None,
                "href": f"/knowledge/{entry.id}",
            }
        )
    return items


def _request_title(ctx: AppContext, principal: Principal, request: ApprovalRequest) -> str:
    """Title of the entry concerned, only if the caller may read it."""
    entry = (
        ctx.store.get_governed(KnowledgeEntry, request.target_entity_id)
        if request.target_entity_id
        else None
    )
    if entry is not None and ctx.authz.can_read(principal, entry):
        return entry.title
    return "Permintaan terbit pengetahuan"


def _approval_items(ctx: AppContext, principal: Principal) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    since = ctx.clock() - timedelta(days=RESULT_WINDOW_DAYS)
    for request in ctx.store.list_governed(ApprovalRequest):
        if request.deleted_at is not None:
            continue
        title = _request_title(ctx, principal, request)
        archiving = request.request_type == ARCHIVING
        if (
            request.status == "PENDING"
            and awaits(principal, request)  # own turn only: lead first, then MP
            and ctx.authz.can_read(principal, request)
        ):
            items.append(
                {
                    "key": f"REVIEW_REQUEST:{request.id}",
                    "type": "REVIEW_REQUEST",
                    "severity": "WARNING",
                    "title": title,
                    "detail": (
                        "Arsip menunggu persetujuan Anda"
                        if archiving
                        else "Menunggu pemeriksaan Anda"
                    ),
                    "date": request.created_at.date().isoformat(),
                    "href": "/approvals",
                }
            )
        elif (
            request.requested_by == principal.user_id
            and request.status in {"APPROVED", "REJECTED"}
            and request.decided_at is not None
            and request.decided_at.date() >= since
        ):
            approved = request.status == "APPROVED"
            items.append(
                {
                    "key": f"REVIEW_RESULT:{request.id}:{request.status}",
                    "type": "REVIEW_RESULT",
                    "severity": "INFO" if approved else "WARNING",
                    "title": title,
                    "detail": _RESULT_TEXT[archiving, approved],
                    "date": request.decided_at.date().isoformat(),
                    "href": "/approvals",
                }
            )
    return items


@router.get("/notifications")
def list_notifications(ctx: Ctx, principal: CurrentPrincipal) -> dict[str, Any]:
    """The caller's notifications, most urgent first; nothing is stored or marked read."""
    items = _deadline_items(ctx, principal) + _review_items(ctx, principal)
    items += _approval_items(ctx, principal)
    items.sort(key=lambda n: (_SEVERITY_ORDER[n["severity"]], n["date"] or "9999-12-31"))
    return {
        "data": items,
        "meta": {"dataLabel": "SIMULATED_DATA", "total": len(items), "channel": "IN_APP"},
    }
