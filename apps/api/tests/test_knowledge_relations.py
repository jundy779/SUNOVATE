"""Relations between knowledge entries (DEC-20261221-02, BR-40, BR-42).

SIMULATED_DATA only. Seed: K10 partly revokes K8 (scope "Pasal 10 ayat (2) (contoh)"), K1
implements K8, and the cover-only K9 (PSUN, RESTRICTED) refers to K8.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from sunovate_api.context import build_runtime
from sunovate_api.main import create_app
from sunovate_api.store.dataset import sid
from sunovate_api.store.simulated import SimulatedBackend, SimulatedStore
from sunovate_api.testing import REFERENCE_DATE, login, make_client, make_settings

API = "/api/v1"
K1, K3, K8, K9, K10 = (sid(f"knowledge:K{n}") for n in (1, 3, 8, 9, 10))
R1 = sid("relation:R1")


def _client(store: SimulatedStore) -> TestClient:
    settings = make_settings(data_backend="simulated")
    runtime = build_runtime(settings, backend=SimulatedBackend(store), clock=lambda: REFERENCE_DATE)
    return TestClient(create_app(settings, runtime))


def _relations(client: TestClient, headers: dict[str, str], entry: object) -> list[dict[str, Any]]:
    response = client.get(f"{API}/knowledge/{entry}", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()["data"]["relations"]


def _add(client: TestClient, headers: dict[str, str], source: object, **body: object) -> Any:
    payload = {key: str(value) if key == "targetEntryId" else value for key, value in body.items()}
    return client.post(f"{API}/knowledge/{source}/relations", json=payload, headers=headers)


def test_target_shows_incoming_relations_with_scope() -> None:
    client = make_client()
    relations = _relations(client, login(client, "sim.lead.psun"), K8)
    by_type = {r["relationType"]: r for r in relations}
    assert set(by_type) == {"REVOKES", "IMPLEMENTS", "REFERENCES"}
    revokes = by_type["REVOKES"]
    assert revokes["direction"] == "INCOMING"
    assert revokes["scopeText"] == "Pasal 10 ayat (2) (contoh)"
    assert revokes["entry"]["id"] == str(K10)
    assert by_type["REFERENCES"]["entry"]["id"] == str(K9)


def test_source_shows_outgoing_relation() -> None:
    client = make_client()
    relations = _relations(client, login(client, "sim.staff.pppsun"), K10)
    assert [(r["relationType"], r["direction"], r["entry"]["id"]) for r in relations] == [
        ("REVOKES", "OUTGOING", str(K8))
    ]


def test_relation_to_an_unreadable_entry_is_left_out() -> None:
    client = make_client()
    headers = login(client, "sim.staff.pppsun")
    response = client.get(f"{API}/knowledge/{K8}", headers=headers)
    relations = response.json()["data"]["relations"]
    assert {r["entry"]["id"] for r in relations} == {str(K10), str(K1)}
    assert "Juknis" not in response.text
    assert str(K9) not in response.text


def test_a_relation_never_changes_the_status_of_either_entry() -> None:
    client = make_client()
    headers = login(client, "sim.lead.psun")
    for entry in (K8, K10):
        body = client.get(f"{API}/knowledge/{entry}", headers=headers).json()["data"]
        assert body["lifecycleStatus"] == "PUBLISHED"


def test_owner_adds_relations_and_scope_tells_partial_revocations_apart() -> None:
    store = SimulatedStore()
    client = _client(store)
    headers = login(client, "sim.lead.psun")
    first = _add(
        client,
        headers,
        K10,
        targetEntryId=K1,
        relationType="REVOKES",
        scopeText="Pasal 3 (contoh)",
        note="SIMULASI",
    )
    assert first.status_code == 201, first.text
    assert any(
        r["entry"]["id"] == str(K1) and r["scopeText"] == "Pasal 3 (contoh)"
        for r in first.json()["data"]
    )
    other_scope = _add(
        client, headers, K10, targetEntryId=K1, relationType="REVOKES", scopeText="Pasal 4"
    )
    assert other_scope.status_code == 201, other_scope.text
    same = _add(
        client, headers, K10, targetEntryId=K1, relationType="REVOKES", scopeText="Pasal 3 (contoh)"
    )
    assert same.status_code == 409
    assert same.json()["code"] == "RELATION_EXISTS"
    logs = [log for log in store.audit_logs("RELATION_ADD") if log.entity_id == K10]
    assert sorted((log.detail or {})["scopeText"] for log in logs) == [
        "Pasal 3 (contoh)",
        "Pasal 4",
    ]


def test_invalid_relations_are_refused() -> None:
    client = make_client()
    headers = login(client, "sim.lead.psun")
    itself = _add(client, headers, K10, targetEntryId=K10, relationType="REFERENCES")
    assert itself.status_code == 422
    unreadable = _add(client, headers, K10, targetEntryId=K3, relationType="REFERENCES")
    assert unreadable.status_code == 404
    unknown_type = _add(client, headers, K10, targetEntryId=K1, relationType="CANCELS")
    assert unknown_type.status_code == 422


def test_readers_outside_the_source_team_cannot_add_or_remove() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    added = _add(client, staff, K10, targetEntryId=K1, relationType="REFERENCES")
    assert added.status_code == 403
    removed = client.delete(f"{API}/knowledge/{K10}/relations/{R1}", headers=staff)
    assert removed.status_code == 403


def test_owner_removes_a_relation_only_from_its_source() -> None:
    store = SimulatedStore()
    client = _client(store)
    headers = login(client, "sim.lead.psun")
    from_target = client.delete(f"{API}/knowledge/{K8}/relations/{R1}", headers=headers)
    assert from_target.status_code == 404
    removed = client.delete(f"{API}/knowledge/{K10}/relations/{R1}", headers=headers)
    assert removed.status_code == 200, removed.text
    assert removed.json()["data"] == []
    assert "REVOKES" not in {r["relationType"] for r in _relations(client, headers, K8)}
    logs = [log for log in store.audit_logs("RELATION_REMOVE") if log.entity_id == K10]
    assert len(logs) == 1
    assert logs[0].detail is not None
    assert logs[0].detail["relationType"] == "REVOKES"
    again = client.delete(f"{API}/knowledge/{K10}/relations/{R1}", headers=headers)
    assert again.status_code == 404
