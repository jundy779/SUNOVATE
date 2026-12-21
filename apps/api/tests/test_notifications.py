"""In-app notifications (DEC-20261221-03). SIMULATED_DATA only; clock fixed at 2026-10-01.

Notifications are computed from what the caller may read and concern only the caller: work
assigned to them, knowledge they own, requests awaiting their decision, decisions on their own
requests. They disappear by themselves once the work is done.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from sunovate_api.store.dataset import sid
from sunovate_api.testing import login, make_client

API = "/api/v1"
K1 = sid("knowledge:K1")


def _notifications(client: TestClient, user: str) -> list[dict[str, Any]]:
    response = client.get(f"{API}/notifications", headers=login(client, user))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["meta"]["total"] == len(body["data"])
    return body["data"]


def test_requires_sign_in() -> None:
    assert make_client().get(f"{API}/notifications").status_code == 401


def test_staff_sees_only_their_own_overdue_follow_up() -> None:
    items = _notifications(make_client(), "sim.staff.pppsun")
    assert [(n["type"], n["severity"], n["detail"], n["href"]) for n in items] == [
        ("DEADLINE", "RISK", "Terlambat", "/work-monitoring")
    ]
    assert items[0]["title"] == "Tindak lanjut: SIMULASI - Lengkapi catatan masukan"


def test_items_are_ordered_from_most_urgent() -> None:
    items = _notifications(make_client(), "sim.lead.psun")
    assert [n["severity"] for n in items] == ["RISK", "WARNING", "INFO"]
    review = next(n for n in items if n["type"] == "KNOWLEDGE_REVIEW")
    assert review["href"] == f"/knowledge/{K1}"
    assert review["detail"] == "Lewat jadwal tinjau"


def test_requests_reach_the_decider_but_never_the_requester() -> None:
    client = make_client()
    coordinator = _notifications(client, "sim.coordinator")
    assert [n["title"] for n in coordinator if n["type"] == "REVIEW_REQUEST"] == [
        "SIMULASI - SOP Pencatatan Tindak Lanjut Rapat"
    ]
    owner = _notifications(client, "sim.owner.ppsun")
    assert not [n for n in owner if n["type"].startswith("REVIEW_R")]


def test_readers_outside_the_scope_get_nothing() -> None:
    client = make_client()
    for user in ("sim.reviewer.akpsun", "sim.auditor", "sim.readonly.dhtv", "sim.admin"):
        assert _notifications(client, user) == [], user


def test_a_decision_moves_the_notification_from_decider_to_requester() -> None:
    client = make_client()
    coordinator = login(client, "sim.coordinator")
    pending = client.get(
        f"{API}/approvals", params={"status": "PENDING"}, headers=coordinator
    ).json()["data"][0]
    decided = client.post(
        f"{API}/approvals/{pending['id']}/decision",
        json={"decision": "APPROVE", "revision": pending["revision"], "reason": "Sudah sesuai."},
        headers=coordinator,
    )
    assert decided.status_code == 200, decided.text
    assert not [
        n for n in _notifications(client, "sim.coordinator") if n["type"] == "REVIEW_REQUEST"
    ]
    results = [n for n in _notifications(client, "sim.owner.ppsun") if n["type"] == "REVIEW_RESULT"]
    assert [(n["detail"], n["severity"]) for n in results] == [("Disetujui dan terbit", "INFO")]


def test_scheduling_the_review_clears_the_notification() -> None:
    client = make_client()
    lead = login(client, "sim.lead.psun")
    entry = client.get(f"{API}/knowledge/{K1}", headers=lead).json()["data"]
    response = client.post(
        f"{API}/knowledge/{K1}/review-schedule",
        json={"revision": entry["revision"], "nextReviewDate": "2027-03-01", "reviewed": True},
        headers=lead,
    )
    assert response.status_code == 200, response.text
    assert "KNOWLEDGE_REVIEW" not in {n["type"] for n in _notifications(client, "sim.lead.psun")}
