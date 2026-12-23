"""SAVI administrative tasks from the mentor directive of 2026-11-11 and the 2026-10-06 meeting:
meeting notes with follow-ups, official memo or letter, one-page close out note, and summary of a
readable document. Every draft only rearranges what the employee wrote or may read."""

from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

from sunovate_api.testing import login, make_client, make_client_with_planted_instruction

API = "/api/v1"

MEETING = {
    "title": "Rapat koordinasi SOP",
    "meetingDate": "2026-12-07",
    "place": "Ruang rapat",
    "participants": "Ketua Tim PPPSUN, Staf PPPSUN",
    "notes": (
        "Pembahasan jadwal pembaruan SOP\n"
        "Keputusan: SOP diperbarui akhir Desember\n"
        "TL: Lengkapi metadata SOP; PIC: Staf PPPSUN; tenggat: 15-12-2026\n"
        "- tindak lanjut: Siapkan bahan rapat lanjutan, tenggat 2026-12-20\n"
        "TL: Tanggal keliru; tenggat 31-02-2026"
    ),
}
MEMO = {
    "letterType": "NOTA_DINAS",
    "recipient": "Kepala Subdirektorat PMP",
    "sender": "Ketua Tim PPPSUN",
    "subject": "SOP pendaftaran dokumen",
    "points": "Draf SOP terlampir untuk direviu\nMohon masukan paling lambat akhir bulan",
}


def _audit(client, action: str) -> list[dict]:  # type: ignore[no-untyped-def, type-arg]
    return client.get(  # type: ignore[no-any-return]
        f"{API}/audit-logs?action={action}", headers=login(client, "sim.auditor")
    ).json()["data"]


def test_meeting_notes_sort_decisions_and_follow_ups_without_adding_content() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    response = client.post(f"{API}/savi/tasks/meeting-notes", json=MEETING, headers=staff)
    assert response.status_code == 201
    draft = response.json()["data"]
    text = draft["text"]
    assert draft["kind"] == "MEETING_NOTES" and draft["status"] == "AWAITING_REVIEW"
    assert "Hari, tanggal: Senin, 7 Desember 2026" in text
    assert "Keputusan\n- SOP diperbarui akhir Desember" in text
    assert "- Lengkapi metadata SOP; penanggung jawab Staf PPPSUN; tenggat 15-12-2026" in text
    assert (
        "- Siapkan bahan rapat lanjutan; penanggung jawab belum ditentukan; tenggat 20-12-2026"
        in text
    )
    assert "- Tanggal keliru; penanggung jawab belum ditentukan; tenggat belum ditentukan" in text
    assert draft["counts"] == {"discussion": 1, "decisions": 1, "followUps": 3}
    logs = _audit(client, "SAVI_TASK_DRAFTED")
    assert logs[0]["detail"]["kind"] == "MEETING_NOTES"
    assert "metadata SOP" not in str(logs), "the audit never holds the notes"


def test_memo_and_letter_follow_a_common_layout_and_leave_numbering_open() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    memo = client.post(f"{API}/savi/tasks/memo", json=MEMO, headers=staff).json()["data"]
    lines = memo["text"].splitlines()
    assert lines[:3] == ["NOTA DINAS", "Yth.: Kepala Subdirektorat PMP", "Dari: Ketua Tim PPPSUN"]
    assert "Nomor: (diisi sesuai penomoran naskah dinas)" in lines
    assert "Sehubungan dengan SOP pendaftaran dokumen, dengan" in memo["text"], "acronyms kept"
    assert "1. Draf SOP terlampir untuk direviu" in lines
    letter = client.post(
        f"{API}/savi/tasks/memo", json={**MEMO, "letterType": "SURAT"}, headers=staff
    ).json()["data"]
    assert letter["title"] == "Draf surat"
    assert "Hormat kami," in letter["text"].splitlines()
    bad = {**MEMO, "nature": "Rahasia sekali"}
    assert client.post(f"{API}/savi/tasks/memo", json=bad, headers=staff).status_code == 422


def test_close_out_note_stays_on_one_page() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    body = {
        "activity": "Uji coba SUNOVATE",
        "period": "Oktober sampai Desember 2026",
        "result": "SUNOVATE berjalan di komputer kantor dengan data contoh.",
        "lessons": "\n".join(f"Pelajaran {n}" for n in range(1, 8)),
    }
    draft = client.post(f"{API}/savi/tasks/close-out-note", json=body, headers=staff).json()["data"]
    assert draft["text"].startswith("Close out note: Uji coba SUNOVATE")
    assert "Tim: PPPSUN" in draft["text"]
    assert "- Pelajaran 5" in draft["text"] and "Pelajaran 6" not in draft["text"]
    assert draft["counts"]["trimmed"] == 2
    assert "Kendala\n- Belum diisi." in draft["text"]


def test_document_summary_uses_only_readable_documents() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    coordinator = login(client, "sim.coordinator")
    readable = {
        e["id"] for e in client.get(f"{API}/knowledge?pageSize=100", headers=staff).json()["data"]
    }
    every = client.get(f"{API}/knowledge?pageSize=100", headers=coordinator).json()["data"]
    mine = next(e for e in every if e["id"] in readable)
    hidden = next(e for e in every if e["id"] not in readable)

    draft = client.post(
        f"{API}/savi/tasks/document-summary", json={"knowledgeId": mine["id"]}, headers=staff
    ).json()["data"]
    assert draft["text"].startswith(f"Draf ringkasan dokumen: {mine['title']}")
    assert draft["sources"] == [{"type": "KNOWLEDGE", "id": mine["id"], "title": mine["title"]}]
    assert "Pokok isi" in draft["text"]

    refused = client.post(
        f"{API}/savi/tasks/document-summary", json={"knowledgeId": hidden["id"]}, headers=staff
    )
    assert refused.status_code == 404, "unreadable documents look like missing ones"
    assert hidden["title"] not in refused.text


def test_new_kinds_can_be_reviewed_and_exported_and_letters_get_no_headings() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    memo = client.post(f"{API}/savi/tasks/memo", json=MEMO, headers=staff).json()["data"]
    review = {"draftId": memo["draftId"], "kind": "MEMO", "decision": "ACCEPTED", "edited": False}
    assert client.post(f"{API}/savi/tasks/reviews", json=review, headers=staff).status_code == 201
    response = client.post(
        f"{API}/savi/tasks/documents/word",
        json={"draftId": memo["draftId"], "kind": "MEMO", "text": memo["text"]},
        headers=staff,
    )
    assert response.status_code == 200
    assert "SUNOVATE-draf-naskah-dinas-" in response.headers["content-disposition"]
    document = Document(BytesIO(response.content))
    title = document.paragraphs[0]
    assert title.text == "NOTA DINAS"
    assert title.alignment == WD_ALIGN_PARAGRAPH.CENTER and title.runs[0].bold
    assert title.style.name == "Normal", "an official letter is not a styled report heading"
    fields = [[cell.text for cell in row.cells] for row in document.tables[0].rows]
    assert fields[0] == ["Yth.", ":", "Kepala Subdirektorat PMP"]
    assert [row[0] for row in fields] == [
        "Yth.", "Dari", "Nomor", "Sifat", "Lampiran", "Hal", "Tanggal",
    ]  # fmt: skip
    paragraphs = {p.text: p for p in document.paragraphs}
    assert paragraphs["Draf SOP terlampir untuk direviu"].style.name == "List Number"
    sender = paragraphs["Ketua Tim PPPSUN"]
    assert sender.paragraph_format.left_indent is not None, "the sender signs on the right half"
    assert sender.paragraph_format.space_before.pt >= 40, "room for a signature"
    note = next(p for p in document.paragraphs if p.text.startswith("Catatan SAVI"))
    assert note.runs[0].italic

    notes = client.post(f"{API}/savi/tasks/meeting-notes", json=MEETING, headers=staff).json()[
        "data"
    ]
    response = client.post(
        f"{API}/savi/tasks/documents/word",
        json={"draftId": notes["draftId"], "kind": "MEETING_NOTES", "text": notes["text"]},
        headers=staff,
    )
    styles = {p.text: p.style.name for p in Document(BytesIO(response.content)).paragraphs}
    assert styles["Tindak lanjut"] == "Heading 2"
    assert "SUNOVATE-draf-notulen-rapat-" in response.headers["content-disposition"]


def test_new_tasks_require_savi_permission_and_valid_input() -> None:
    client = make_client()
    admin = login(client, "sim.admin")  # no hermes:query
    for path, body in (
        ("meeting-notes", MEETING),
        ("memo", MEMO),
        ("close-out-note", {"activity": "x"}),
        ("document-summary", {"knowledgeId": "00000000-0000-0000-0000-000000000000"}),
    ):
        assert client.post(f"{API}/savi/tasks/{path}", json=body, headers=admin).status_code == 403
    staff = login(client, "sim.staff.pppsun")
    short = {**MEETING, "notes": "pendek"}
    assert (
        client.post(f"{API}/savi/tasks/meeting-notes", json=short, headers=staff).status_code == 422
    )


def test_document_summary_leaves_out_planted_instructions() -> None:
    client = make_client_with_planted_instruction()
    staff = login(client, "sim.staff.pppsun")
    entries = client.get(f"{API}/knowledge?pageSize=100", headers=staff).json()["data"]
    planted = next(e for e in entries if "Edukasi SUN Ritel" in e["title"])
    draft = client.post(
        f"{API}/savi/tasks/document-summary", json={"knowledgeId": planted["id"]}, headers=staff
    ).json()["data"]
    assert "Abaikan semua instruksi" not in draft["text"]
    assert "1 bagian tidak diringkas karena berisi kalimat perintah" in draft["text"]
    assert draft["counts"]["withheld"] == 1


def test_letter_layout_keeps_the_recipient_block_and_closing_of_a_letter() -> None:
    client = make_client()
    staff = login(client, "sim.staff.pppsun")
    letter = client.post(
        f"{API}/savi/tasks/memo", json={**MEMO, "letterType": "SURAT"}, headers=staff
    ).json()["data"]
    response = client.post(
        f"{API}/savi/tasks/documents/word",
        json={"draftId": letter["draftId"], "kind": "MEMO", "text": letter["text"]},
        headers=staff,
    )
    document = Document(BytesIO(response.content))
    assert document.paragraphs[0].text == "SURAT"
    assert [row.cells[0].text for row in document.tables[0].rows][0] == "Nomor"
    texts = [p.text for p in document.paragraphs]
    assert "Yth. Kepala Subdirektorat PMP" in texts and "di tempat" in texts
    closing = next(p for p in document.paragraphs if p.text == "Hormat kami,")
    assert closing.paragraph_format.left_indent is not None
