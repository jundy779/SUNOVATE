"""Entries that cannot be downloaded (mentor, DEC-20261223-02). SIMULATED_DATA only.

The text stays readable in SUNOVATE, also by SAVI AI; only taking a file out is refused.
"""

from __future__ import annotations

from io import BytesIO
from typing import Any

from docx import Document
from fastapi.testclient import TestClient

from sunovate_api.store.dataset import sid
from sunovate_api.testing import login, make_client

API = "/api/v1"
K1, K9 = sid("knowledge:K1"), sid("knowledge:K9")
POLICY = f"{API}/knowledge/{K9}/download-policy"


def _audit(client: TestClient, action: str) -> list[dict[str, Any]]:
    response = client.get(
        f"{API}/audit-logs", params={"action": action}, headers=login(client, "sim.admin")
    )
    assert response.status_code == 200, response.text
    return response.json()["data"]


def _entry(client: TestClient, headers: dict[str, str]) -> dict[str, Any]:
    return client.get(f"{API}/knowledge/{K9}", headers=headers).json()["data"]


def test_blocked_entry_is_readable_but_not_downloadable() -> None:
    client = make_client()
    lead = login(client, "sim.lead.psun")
    entry = _entry(client, lead)
    assert entry["downloadAllowed"] is False
    assert len(entry["sections"]) == 3  # stored and shown in full

    refused = client.get(f"{API}/exports/knowledge/{K9}", headers=lead)
    assert refused.status_code == 403
    assert "tidak bisa diunduh" in refused.json()["message"]
    denied = [log for log in _audit(client, "ACCESS_DENIED") if log["entityId"] == str(K9)]
    assert denied and denied[0]["detail"] == {"reason": "download_not_allowed"}


def test_savi_still_answers_from_a_blocked_entry() -> None:
    client = make_client()
    response = client.post(
        f"{API}/hermes/query",
        json={"question": "Bagaimana rapat penetapan hasil lelang dilakukan?"},
        headers=login(client, "sim.lead.psun"),
    )
    data = response.json()["data"]
    assert data["decision"] == "ANSWERED"
    assert str(K9) in {c["knowledgeEntryId"] for c in data["citations"]}


def test_word_file_holds_the_readable_text_and_is_audited() -> None:
    client = make_client()
    headers = login(client, "sim.staff.pppsun")
    detail = client.get(f"{API}/knowledge/{K1}", headers=headers).json()["data"]
    response = client.get(f"{API}/exports/knowledge/{K1}", headers=headers)
    assert response.status_code == 200, response.text
    assert response.headers["content-disposition"].endswith('.docx"')
    document = Document(BytesIO(response.content))
    text = "\n".join(p.text for p in document.paragraphs)
    assert document.paragraphs[0].text == detail["title"]
    assert all(section["content"] in text for section in detail["sections"])
    assert "Klasifikasi: Internal" in text
    assert "Diunduh oleh" in document.sections[0].footer.paragraphs[0].text
    log = _audit(client, "KNOWLEDGE_EXPORT")[0]
    assert (log["entityId"], log["detail"]["format"]) == (str(K1), "DOCX")


def test_only_the_owner_lead_or_the_coordinator_sets_the_marker() -> None:
    client = make_client()
    body = {"revision": 1, "downloadAllowed": True}
    for user, expected in (
        ("sim.lead.ppsun", 404),  # another team's lead cannot even see it
        ("sim.staff.pppsun", 403),
        ("sim.auditor", 403),
    ):
        response = client.post(POLICY, json=body, headers=login(client, user))
        assert response.status_code == expected, (user, response.text)

    lead = login(client, "sim.lead.psun")
    allowed = client.post(POLICY, json=body, headers=lead)
    assert allowed.status_code == 200, allowed.text
    assert client.get(f"{API}/exports/knowledge/{K9}", headers=lead).status_code == 200
    assert client.post(POLICY, json=body, headers=lead).status_code == 409  # stale revision

    coordinator = login(client, "sim.coordinator")
    blocked = client.post(
        POLICY, json={"revision": 2, "downloadAllowed": False}, headers=coordinator
    )
    assert blocked.status_code == 200, blocked.text
    assert client.get(f"{API}/exports/knowledge/{K9}", headers=coordinator).status_code == 403
    details = [log["detail"] for log in _audit(client, "SET_DOWNLOAD_POLICY")]
    assert details == [{"downloadAllowed": False}, {"downloadAllowed": True}]


def test_a_lead_cannot_mark_a_shared_entry_of_another_team() -> None:
    client = make_client()
    response = client.post(
        f"{API}/knowledge/{K1}/download-policy",
        json={"revision": 1, "downloadAllowed": False},
        headers=login(client, "sim.lead.ppsun"),
    )
    assert response.status_code == 403


def test_unreadable_and_unpublished_entries_are_not_exported() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    assert client.get(f"{API}/exports/knowledge/{K9}", headers=staff).status_code == 404
    owner = login(client, "sim.owner.ppsun")
    in_review = client.get(f"{API}/exports/knowledge/{sid('knowledge:K7')}", headers=owner)
    assert in_review.status_code == 409
