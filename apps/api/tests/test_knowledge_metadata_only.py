"""Cover-and-metadata-only knowledge entries (meeting 2026-10-06, DEC-20261221-01).

SIMULATED_DATA only. Such an entry stores no document text: it shows no sections, is found by its
title alone, and never reaches SAVI AI, even when a section slipped into the store.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from sunovate_api.authz.service import AuthorizationService
from sunovate_api.context import build_runtime
from sunovate_api.hermes.retrieval import RetrievalService
from sunovate_api.main import create_app
from sunovate_api.store.dataset import build_dataset, sid
from sunovate_api.store.records import DocumentChunk, KnowledgeEntry
from sunovate_api.store.simulated import SimulatedBackend, SimulatedStore
from sunovate_api.testing import REFERENCE_DATE, login, make_client, make_settings

API = "/api/v1"
K9 = sid("knowledge:K9")
MARKER = "PENANDA-UJI-ISI-SAMPUL"
SLIPPED_TEXT = (
    f"{MARKER} Penetapan hasil lelang dilakukan berdasarkan imbal hasil rata-rata tertimbang "
    "dalam rapat penetapan hasil lelang."
)
QUESTION = "Bagaimana penetapan hasil lelang berdasarkan imbal hasil rata-rata tertimbang?"


def _client_with_slipped_section(*, cover_only: bool) -> TestClient:
    """K9 with a section that should never exist; ``cover_only=False`` is the control."""
    store = SimulatedStore()
    entry = store.get_governed(KnowledgeEntry, K9)
    assert entry is not None and entry.metadata_only
    if not cover_only:
        entry.metadata_only = False
    chunk = DocumentChunk(
        document_version_id=sid("docver:K9:1"),
        knowledge_entry_id=K9,
        chunk_index=0,
        section_label="Isi",
        content=SLIPPED_TEXT,
    )
    with store.transaction():
        store.insert(chunk)
    return _client(store)


def _client(store: SimulatedStore) -> TestClient:
    settings = make_settings(data_backend="simulated")
    runtime = build_runtime(settings, backend=SimulatedBackend(store), clock=lambda: REFERENCE_DATE)
    return TestClient(create_app(settings, runtime))


def _ask(client: TestClient, headers: dict[str, str]) -> dict[str, Any]:
    response = client.post(f"{API}/hermes/query", json={"question": QUESTION}, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]


def test_seed_cover_entry_shows_metadata_without_text() -> None:
    client = make_client()
    response = client.get(f"{API}/knowledge/{K9}", headers=login(client, "sim.lead.psun"))
    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["metadataOnly"] is True
    assert body["lifecycleStatus"] == "PUBLISHED"
    assert body["sections"] == []
    assert [doc["title"] for doc in body["documents"]] == [
        "Sampul - SIMULASI Juknis Penetapan Hasil Lelang"
    ]


def test_cover_entry_is_never_a_savi_source_even_with_a_slipped_section() -> None:
    client = _client_with_slipped_section(cover_only=True)
    headers = login(client, "sim.lead.psun")
    data = _ask(client, headers)
    assert str(K9) not in {c["knowledgeEntryId"] for c in data["citations"]}
    assert MARKER not in str(data)
    detail = client.get(f"{API}/knowledge/{K9}", headers=headers)
    assert detail.json()["data"]["sections"] == []
    assert MARKER not in detail.text


def test_control_the_same_section_on_a_normal_entry_is_cited() -> None:
    client = _client_with_slipped_section(cover_only=False)
    data = _ask(client, login(client, "sim.lead.psun"))
    assert str(K9) in {c["knowledgeEntryId"] for c in data["citations"]}


def test_retrieval_leaves_cover_entries_out_unless_search_asks() -> None:
    store = SimulatedStore()
    authz = AuthorizationService(store)
    principal = authz.principal_for(sid("user:sim.lead.psun"))
    retrieval = RetrievalService(store, authz)
    assert K9 not in {e.id for e in retrieval.authorized_entries(principal)}
    assert K9 in {e.id for e in retrieval.authorized_entries(principal, include_metadata_only=True)}


def test_search_finds_cover_entry_by_title_only() -> None:
    client = make_client()
    headers = login(client, "sim.lead.psun")
    hits = client.get(f"{API}/search", params={"q": "juknis penetapan"}, headers=headers)
    assert hits.status_code == 200, hits.text
    cover = [h for h in hits.json()["data"] if h["knowledgeEntryId"] == str(K9)]
    assert len(cover) == 1
    assert cover[0]["metadataOnly"] is True
    assert cover[0]["sectionLabel"] is None
    assert "Isi dokumen tidak disimpan" in cover[0]["snippet"]
    # The cover note is not searchable text: words that appear only there find nothing.
    by_note = client.get(f"{API}/search", params={"q": "nomor tanggal"}, headers=headers)
    assert str(K9) not in {h["knowledgeEntryId"] for h in by_note.json()["data"]}


def test_cover_entry_is_hidden_from_readers_outside_its_team() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    assert client.get(f"{API}/knowledge/{K9}", headers=staff).status_code == 404
    hits = client.get(f"{API}/search", params={"q": "juknis penetapan"}, headers=staff)
    assert str(K9) not in {h["knowledgeEntryId"] for h in hits.json()["data"]}


def _create(client: TestClient, headers: dict[str, str], summary: str) -> Any:
    return client.post(
        f"{API}/knowledge",
        json={
            "title": "SIMULASI - Naskah sampul uji",
            "knowledgeType": "POLICY",
            "summary": summary,
            "classificationCode": "INTERNAL",
            "ownerTeamId": str(sid("team:PSUN")),
            "metadataOnly": True,
        },
        headers=headers,
    )


def test_create_cover_entry_limits_the_cover_note_and_is_audited() -> None:
    store = SimulatedStore()
    client = _client(store)
    headers = login(client, "sim.lead.psun")
    too_long = _create(client, headers, "Keterangan sampul. " * 20)
    assert too_long.status_code == 422, too_long.text
    created = _create(client, headers, "Sampul contoh: nomor dan tanggal naskah.")
    assert created.status_code == 201, created.text
    body = created.json()["data"]
    assert body["metadataOnly"] is True
    logs = [log for log in store.audit_logs("CREATE") if str(log.entity_id) == body["id"]]
    assert logs and logs[0].detail == {"metadataOnly": True}

    update = client.patch(
        f"{API}/knowledge/{body['id']}",
        json={"revision": body["revision"], "summary": "Keterangan sampul. " * 20},
        headers=headers,
    )
    assert update.status_code == 422, update.text
    assert "Keterangan sampul" in update.json()["message"]


def test_normal_entries_keep_the_long_summary_limit() -> None:
    client = make_client()
    headers = login(client, "sim.lead.psun")
    response = client.post(
        f"{API}/knowledge",
        json={
            "title": "SIMULASI - Ringkasan biasa",
            "knowledgeType": "POLICY",
            "summary": "Ringkasan pengetahuan biasa. " * 20,
            "classificationCode": "INTERNAL",
            "ownerTeamId": str(sid("team:PSUN")),
        },
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["data"]["metadataOnly"] is False


def test_user_facing_seed_text_has_no_internal_label() -> None:
    dataset = build_dataset()
    texts = [entry.source_note or "" for entry in dataset.knowledge]
    assert any(text.startswith("Data contoh") for text in texts)
    assert not [text for text in texts if "SIMULATED_DATA" in text]
