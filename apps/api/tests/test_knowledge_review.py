"""Periodic knowledge review dates (meeting 2026-10-06, DEC-20261208-01)."""

from datetime import date
from typing import Any

from fastapi.testclient import TestClient

from sunovate_api.store.dataset import REFERENCE_DATE, sid
from sunovate_api.testing import login, make_client

API = "/api/v1/knowledge"
K1, K2, K5, K4 = (str(sid(f"knowledge:{key}")) for key in ("K1", "K2", "K5", "K4"))


def _entry(client: TestClient, headers: dict[str, str], entry_id: str) -> dict[str, Any]:
    response = client.get(f"{API}/{entry_id}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_review_state_is_derived_from_the_date() -> None:
    client = make_client()
    headers = login(client, "sim.coordinator")
    assert date(2026, 10, 1) == REFERENCE_DATE
    k2, k5, k1 = (_entry(client, headers, i) for i in (K2, K5, K1))
    assert (k2["nextReviewDate"], k2["reviewState"]) == ("2026-09-30", "OVERDUE")
    assert (k5["nextReviewDate"], k5["reviewState"]) == ("2026-10-20", "DUE_SOON")
    assert (k1["nextReviewDate"], k1["reviewState"]) == ("2027-01-05", "SCHEDULED")
    k4 = _entry(client, headers, K4)
    assert k4["nextReviewDate"] is None and k4["reviewState"] is None


def test_list_filter_and_dashboard_count_only_readable_entries() -> None:
    client = make_client()
    coordinator = login(client, "sim.coordinator")
    listed = client.get(API, params={"review": "ATTENTION", "pageSize": 100}, headers=coordinator)
    assert listed.status_code == 200, listed.text
    assert {item["id"] for item in listed.json()["data"]} == {K2, K5}
    overdue = client.get(API, params={"review": "OVERDUE"}, headers=coordinator).json()["data"]
    assert [item["id"] for item in overdue] == [K2]
    summary = client.get("/api/v1/dashboard/summary", headers=coordinator).json()["data"]
    assert summary["metrics"]["knowledgeReviewDue"] == 2

    # K2 is a PPSUN team-only entry: a PPPSUN staff member neither sees nor counts it.
    staff = login(client, "sim.staff.pppsun")
    staff_ids = {
        item["id"]
        for item in client.get(API, params={"review": "ATTENTION"}, headers=staff).json()["data"]
    }
    assert K2 not in staff_ids and K5 in staff_ids
    staff_summary = client.get("/api/v1/dashboard/summary", headers=staff).json()["data"]
    assert staff_summary["metrics"]["knowledgeReviewDue"] == len(staff_ids)


def test_owner_confirms_review_on_a_published_entry() -> None:
    client = make_client()
    headers = login(client, "sim.owner.ppsun")
    before = _entry(client, headers, K2)
    assert before["lifecycleStatus"] == "PUBLISHED"
    response = client.post(
        f"{API}/{K2}/review-schedule",
        json={"revision": before["revision"], "nextReviewDate": "2027-04-01", "reviewed": True},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["nextReviewDate"] == "2027-04-01"
    assert data["reviewState"] == "SCHEDULED"
    assert data["lifecycleStatus"] == "PUBLISHED"
    assert data["revision"] == before["revision"] + 1
    auditor = login(client, "sim.auditor")
    logs = client.get(
        "/api/v1/audit-logs", params={"action": "REVIEW_CONFIRMED"}, headers=auditor
    ).json()["data"]
    assert logs[0]["detail"] == {"previousReviewDate": "2026-09-30", "nextReviewDate": "2027-04-01"}


def test_schedule_rejects_past_dates_stale_revisions_and_other_teams() -> None:
    client = make_client()
    owner = login(client, "sim.owner.ppsun")
    revision = _entry(client, owner, K2)["revision"]
    past = client.post(
        f"{API}/{K2}/review-schedule",
        json={"revision": revision, "nextReviewDate": "2026-10-01"},
        headers=owner,
    )
    assert past.status_code == 409
    too_far = client.post(
        f"{API}/{K2}/review-schedule",
        json={"revision": revision, "nextReviewDate": "2032-01-01"},
        headers=owner,
    )
    assert too_far.status_code == 409
    stale = client.post(
        f"{API}/{K2}/review-schedule",
        json={"revision": revision + 5, "nextReviewDate": "2027-01-01"},
        headers=owner,
    )
    assert stale.status_code == 409
    # K5 is a PPPSUN entry shared with the directorate: readable, but not writable by PPSUN.
    k5 = _entry(client, owner, K5)
    other_team = client.post(
        f"{API}/{K5}/review-schedule",
        json={"revision": k5["revision"], "nextReviewDate": "2027-01-01"},
        headers=owner,
    )
    assert other_team.status_code == 403
    # A reader without knowledge:update is refused before anything else.
    reviewer = login(client, "sim.reviewer.akpsun")
    refused = client.post(
        f"{API}/{K2}/review-schedule",
        json={"revision": revision, "nextReviewDate": "2027-01-01"},
        headers=reviewer,
    )
    assert refused.status_code in (403, 404)


def test_create_accepts_an_optional_review_date() -> None:
    client = make_client()
    headers = login(client, "sim.owner.ppsun")
    team_id = str(sid("team:PPSUN"))
    body = {
        "title": "SIMULASI - Catatan Uji Tinjau Ulang",
        "knowledgeType": "SOP",
        "summary": "Catatan simulasi untuk menguji tanggal tinjau ulang.",
        "classificationCode": "INTERNAL",
        "ownerTeamId": team_id,
        "nextReviewDate": "2027-03-01",
    }
    created = client.post(API, json=body, headers=headers)
    assert created.status_code == 201, created.text
    assert created.json()["data"]["nextReviewDate"] == "2027-03-01"
    rejected = client.post(API, json={**body, "nextReviewDate": "2026-09-01"}, headers=headers)
    assert rejected.status_code == 409
