"""SAVI administrative tasks: SAVI prepares a draft, the employee reviews it (DEC-20261111-02).

Mentor directive 2026-11-11: work recap, meeting notes with follow-ups, official memo or letter,
and document summary. A one-page close out note follows the 2026-10-06 meeting request for a
standard close out format. Every draft is assembled by rules from data the caller may already
read (Monitoring Kerja, a readable knowledge entry) or from notes the employee typed; none needs
a language model, so all run today. Nothing is stored or sent: the draft is returned to the
employee, who edits and then accepts or rejects it. Only the decision and counts are audited,
never the text, so the audit trail cannot leak content.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from io import BytesIO
from typing import Annotated, Any, Final, Literal
from uuid import UUID, uuid4

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import Field

from ..authz.dependencies import Ctx, require
from ..authz.principal import Principal
from ..core.responses import ApiModel, envelope
from ..domain import CLOSED_STATUSES
from ..hermes.scope_guard import is_instruction_like
from ..store.records import KnowledgeEntry, Task
from ._common import readable_or_404
from .dashboard import attention_items
from .exports import _DEADLINE
from .knowledge import _detail_view
from .work import task_view

router = APIRouter(tags=["savi-tasks"])

MAX_ATTENTION_LINES: Final = 15
TaskKind = Literal["WORK_REPORT", "MEETING_NOTES", "MEMO", "CLOSE_OUT_NOTE", "DOCUMENT_SUMMARY"]
_FILENAMES: Final[dict[str, str]] = {
    "WORK_REPORT": "draf-laporan-pekerjaan",
    "MEETING_NOTES": "draf-notulen-rapat",
    "MEMO": "draf-naskah-dinas",
    "CLOSE_OUT_NOTE": "draf-close-out-note",
    "DOCUMENT_SUMMARY": "draf-ringkasan-dokumen",
}
_DAYS: Final = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
_MONTHS: Final = (
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
)  # fmt: skip
_CLASSIFICATION: Final = {
    "PUBLIC": "Terbuka",
    "INTERNAL": "Internal",
    "RESTRICTED": "Terbatas",
    "CONFIDENTIAL": "Rahasia",
}
_KNOWLEDGE_TYPE: Final = {
    "REGULATION": "Peraturan",
    "POLICY": "Kebijakan",
    "STUDY": "Kajian",
    "SOP": "Prosedur kerja",
    "PLAYBOOK": "Panduan kerja",
    "REPORT": "Laporan",
    "MEETING_MATERIAL": "Bahan rapat",
    "CLOSE_OUT_NOTE": "Close out note",
    "LESSON_LEARNED": "Catatan pembelajaran",
    "TACIT_KNOWLEDGE": "Pengetahuan narasumber",
    "DECISION_RECORD": "Catatan keputusan",
    "ARCHIVE": "Arsip",
    "REFERENCE": "Bahan rujukan",
    "OTHER": "Pengetahuan lainnya",
}


def _format_date(value: object) -> str:
    if not value:
        return "tanpa tenggat"
    text = str(value)[:10]  # ISO date, as in the work views
    year, month, day = text.split("-")
    return f"{day}-{month}-{year}"


def build_work_report(ctx: Ctx, principal: Principal) -> dict[str, Any]:
    """Draft weekly work report from records the caller is already allowed to read."""
    store = ctx.store
    tasks = ctx.authz.list_readable(principal, Task)
    views = [task_view(ctx, task) for task in tasks]
    attention = attention_items(ctx, principal)
    today = ctx.clock()
    week_start = today - timedelta(days=today.weekday())
    completed = [
        task
        for task in tasks
        if task.status == "COMPLETED" and week_start <= task.updated_at.date() <= today
    ]
    active = [
        view for view, task in zip(views, tasks, strict=True) if task.status not in CLOSED_STATUSES
    ]
    overdue = sum(view["deadlineState"] == "OVERDUE" for view in views)
    due_soon = sum(view["deadlineState"] in ("DUE_SOON", "DUE_TODAY") for view in views)
    follow_ups_due = sum(item["type"] == "FOLLOW_UP" for item in attention)
    teams = (
        "Seluruh tim Direktorat SUN"
        if principal.all_teams
        else ", ".join(sorted(filter(None, (store.team_code(t) for t in principal.team_ids))))
    )

    lines = [
        f"Draf laporan pekerjaan per {today:%d-%m-%Y}",
        f"Cakupan: {teams}",
        "",
        "Ringkasan",
        f"- Tugas aktif: {len(active)}",
        f"- Tugas terlambat: {overdue}",
        f"- Tugas jatuh tempo dalam waktu dekat: {due_soon}",
        f"- Tindak lanjut terlambat atau jatuh tempo dekat: {follow_ups_due}",
        f"- Tugas selesai minggu ini: {len(completed)}",
        "",
        "Perlu ditindaklanjuti",
    ]
    shown = attention[:MAX_ATTENTION_LINES]
    if shown:
        for item in shown:
            owner = item["assigneeName"] or "belum ditentukan"
            lines.append(
                f"- {item['title']} ({item['ownerTeamCode']}, {item['category'].lower()}): "
                f"{_DEADLINE.get(item['deadlineState'], item['deadlineState']).lower()}, "
                f"tenggat {_format_date(item['dueDate'])}, penanggung jawab {owner}"
            )
        if len(attention) > len(shown):
            lines.append(f"- dan {len(attention) - len(shown)} butir lain di Monitoring Kerja")
    else:
        lines.append("- Tidak ada tugas atau tindak lanjut yang terlambat atau jatuh tempo dekat.")
    if completed:
        lines += ["", "Selesai minggu ini"]
        lines += [f"- {task.title}" for task in completed[:MAX_ATTENTION_LINES]]
    lines += [
        "",
        "Catatan: draf disusun SAVI dari data Monitoring Kerja yang boleh Anda akses. "
        "Periksa dan lengkapi sebelum digunakan.",
    ]
    sources = [{"type": item["type"], "id": item["id"], "title": item["title"]} for item in shown]
    return {
        "draftId": str(uuid4()),
        "kind": "WORK_REPORT",
        "title": "Draf laporan pekerjaan",
        "text": "\n".join(lines),
        "sources": sources,
        "counts": {
            "activeTasks": len(active),
            "overdue": overdue,
            "dueSoon": due_soon,
            "followUpsDue": follow_ups_due,
            "completedThisWeek": len(completed),
            "attentionItems": len(attention),
        },
        "status": "AWAITING_REVIEW",
    }


@router.post("/savi/tasks/work-report", status_code=201, summary="Draft a work report for review")
def create_work_report(
    ctx: Ctx,
    principal: Annotated[
        Principal, Depends(require("hermes:query", "work:read", resource="savi_task"))
    ],
) -> dict[str, Any]:
    draft = build_work_report(ctx, principal)
    with ctx.store.transaction():
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="SAVI_TASK_DRAFTED",
            entity_type="savi_task",
            detail={"kind": draft["kind"], "draftId": draft["draftId"], **draft["counts"]},
        )
    return envelope(draft)


class TaskReview(ApiModel):
    draft_id: str = Field(pattern=r"^[0-9a-f-]{36}$")
    kind: TaskKind
    decision: Literal["ACCEPTED", "REJECTED"]
    edited: bool = False
    note: str | None = Field(default=None, max_length=500)


@router.post("/savi/tasks/reviews", status_code=201, summary="Record the employee's review")
def review_task(
    body: TaskReview,
    ctx: Ctx,
    principal: Annotated[
        Principal, Depends(require("hermes:query", "work:read", resource="savi_task"))
    ],
) -> dict[str, Any]:
    """The employee decides; SAVI never finalises a draft by itself."""
    with ctx.store.transaction():
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="SAVI_TASK_REVIEWED",
            entity_type="savi_task",
            detail={
                "kind": body.kind,
                "draftId": body.draft_id,
                "decision": body.decision,
                "edited": body.edited,
                "hasNote": bool(body.note),
            },
        )
    return envelope(
        {"draftId": body.draft_id, "decision": body.decision, "recordedBy": str(principal.user_id)}
    )


# --- Drafts from the employee's own notes and from readable knowledge -------------------------

MAX_ITEMS: Final = 20
_LINE: Final = 400
_DECISION = re.compile(r"^\s*(?:keputusan|putusan|disepakati)\s*[:\-]\s*", re.IGNORECASE)
_FOLLOW_UP = re.compile(r"^\s*(?:tl|tindak\s+lanjut)\s*[:\-]\s*", re.IGNORECASE)
_PIC = re.compile(r"\b(?:pic|penanggung\s+jawab)\s*:?\s*([^;|]+)", re.IGNORECASE)
_DUE = re.compile(
    r"\btenggat\s*:?\s*(\d{4}-\d{2}-\d{2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{4})", re.IGNORECASE
)


def _clean(text: str) -> str:
    return _XML_UNSAFE.sub("", text).replace("\r\n", "\n").strip()


def _items(text: str) -> list[str]:
    """Non-empty lines without bullet marks, each trimmed to one readable line."""
    items = []
    for raw in _clean(text).split("\n"):
        line = re.sub(r"^\s*(?:[-*•]|\d+[.)])\s*", "", raw).strip()
        if line:
            items.append(line[:_LINE])
    return items[:MAX_ITEMS]


def _lower_first(text: str) -> str:
    """ "Penyampaian draf" -> "penyampaian draf", but "SOP baru" stays "SOP baru"."""
    if len(text) > 1 and text[0].isupper() and text[1].islower():
        return text[0].lower() + text[1:]
    return text


def _long_date(value: date) -> str:
    return f"{value.day} {_MONTHS[value.month - 1]} {value.year}"


def _parse_due(text: str) -> str | None:
    found = _DUE.search(text)
    if not found:
        return None
    raw = found.group(1)
    try:
        if "-" in raw and len(raw.split("-")[0]) == 4:
            parsed = date.fromisoformat(raw)
        else:
            day, month, year = re.split(r"[-/.]", raw)
            parsed = date(int(year), int(month), int(day))
    except ValueError:
        return None
    return f"{parsed:%d-%m-%Y}"


def _draft(kind: str, title: str, lines: list[str], **extra: Any) -> dict[str, Any]:
    return {
        "draftId": str(uuid4()),
        "kind": kind,
        "title": title,
        "text": "\n".join(lines),
        "sources": extra.pop("sources", []),
        "counts": extra.pop("counts", {}),
        "status": "AWAITING_REVIEW",
        **extra,
    }


class MeetingNotesInput(ApiModel):
    title: str = Field(min_length=3, max_length=200)
    meeting_date: date
    place: str | None = Field(default=None, max_length=200)
    participants: str | None = Field(default=None, max_length=2000)
    notes: str = Field(min_length=10, max_length=8000)


def build_meeting_notes(body: MeetingNotesInput) -> dict[str, Any]:
    """Notes typed by the employee, sorted into discussion, decisions and follow-ups.

    Lines starting with "Keputusan:" become decisions; lines starting with "TL:" or
    "Tindak lanjut:" become follow-ups, with "PIC" and "tenggat" picked out when written.
    """
    discussion: list[str] = []
    decisions: list[str] = []
    follow_ups: list[str] = []
    for line in _items(body.notes):
        if _DECISION.match(line):
            decisions.append(_DECISION.sub("", line))
        elif _FOLLOW_UP.match(line):
            item = _FOLLOW_UP.sub("", line)
            pic = _PIC.search(item)
            due = _parse_due(item)
            what = re.split(
                r"[;|]|\b(?:pic|penanggung\s+jawab|tenggat)\b",
                item,
                maxsplit=1,
                flags=re.IGNORECASE,
            )[0].strip(" ,;-")
            follow_ups.append(
                f"{what or item}; penanggung jawab "
                f"{pic.group(1).strip(' ,;') if pic else 'belum ditentukan'}; "
                f"tenggat {due or 'belum ditentukan'}"
            )
        else:
            discussion.append(line)
    day = _DAYS[body.meeting_date.weekday()]
    people = ", ".join(_items((body.participants or "").replace(",", "\n")))
    lines = [
        f"Draf notulen rapat: {_clean(body.title)}",
        f"Hari, tanggal: {day}, {_long_date(body.meeting_date)}",
        f"Tempat: {_clean(body.place or '') or 'belum diisi'}",
        f"Peserta: {people or 'belum diisi'}",
        "",
        "Pokok bahasan",
        *([f"- {line}" for line in discussion] or ["- Belum ada pokok bahasan yang dicatat."]),
        "",
        "Keputusan",
        *([f"- {line}" for line in decisions] or ["- Belum ada keputusan yang dicatat."]),
        "",
        "Tindak lanjut",
        *([f"- {line}" for line in follow_ups] or ["- Belum ada tindak lanjut yang dicatat."]),
        "",
        "Catatan: draf disusun SAVI dari catatan rapat yang Anda tulis, tanpa menambah isi. "
        "Periksa kebenarannya sebelum diedarkan, dan catat tindak lanjut di Monitoring Kerja.",
    ]
    return _draft(
        "MEETING_NOTES",
        "Draf notulen dan tindak lanjut",
        lines,
        counts={
            "discussion": len(discussion),
            "decisions": len(decisions),
            "followUps": len(follow_ups),
        },
    )


class MemoInput(ApiModel):
    letter_type: Literal["NOTA_DINAS", "SURAT"]
    recipient: str = Field(min_length=3, max_length=300)
    sender: str = Field(min_length=3, max_length=300)
    subject: str = Field(min_length=3, max_length=300)
    nature: Literal["Biasa", "Segera", "Sangat Segera"] = "Biasa"
    attachment: str | None = Field(default=None, max_length=200)
    points: str = Field(min_length=10, max_length=6000)


def build_memo(body: MemoInput, today: date) -> dict[str, Any]:
    """Official memo or letter in a common layout; numbering is left for the records unit."""
    points = _items(body.points)
    subject = _clean(body.subject)
    sender = _clean(body.sender)
    header = [
        "Nomor: (diisi sesuai penomoran naskah dinas)",
        f"Sifat: {body.nature}",
        f"Lampiran: {_clean(body.attachment or '') or '-'}",
        f"Hal: {subject}",
        f"Tanggal: {_long_date(today)}",
    ]
    if body.letter_type == "NOTA_DINAS":
        lines = [
            "NOTA DINAS",
            f"Yth.: {_clean(body.recipient)}",
            f"Dari: {sender}",
            *header,
        ]
        closing = ["", "Demikian disampaikan. Atas perhatian Bapak/Ibu, kami ucapkan terima kasih."]
    else:
        lines = ["SURAT", *header, "", f"Yth. {_clean(body.recipient)}", "di tempat"]
        closing = [
            "",
            "Demikian disampaikan. Atas perhatian dan kerja samanya, kami ucapkan terima kasih.",
            "",
            "Hormat kami,",
        ]
    lines += [
        "",
        f"Sehubungan dengan {_lower_first(subject)}, dengan hormat kami sampaikan "
        "hal-hal sebagai berikut.",
        *[f"{number}. {point}" for number, point in enumerate(points, start=1)],
        *closing,
        "",
        sender,
        "",
        "Catatan SAVI: format umum naskah dinas. Sesuaikan dengan ketentuan tata naskah dinas "
        "Kementerian Keuangan yang berlaku dan periksa isinya sebelum ditandatangani.",
    ]
    title = "Draf nota dinas" if body.letter_type == "NOTA_DINAS" else "Draf surat"
    return _draft("MEMO", title, lines, counts={"points": len(points)})


class CloseOutNoteInput(ApiModel):
    activity: str = Field(min_length=3, max_length=200)
    period: str = Field(min_length=3, max_length=100)
    result: str = Field(min_length=10, max_length=1500)
    went_well: str | None = Field(default=None, max_length=2000)
    obstacles: str | None = Field(default=None, max_length=2000)
    lessons: str = Field(min_length=5, max_length=2000)
    recommendations: str | None = Field(default=None, max_length=2000)


CLOSE_OUT_ITEMS: Final = 5  # five points per part keeps the note to one page


def build_close_out_note(body: CloseOutNoteInput, ctx: Ctx, principal: Principal) -> dict[str, Any]:
    """One-page close out note; the layout is a proposal until the mentor sets the standard."""
    team = (
        "Lintas tim"
        if principal.all_teams
        else ", ".join(sorted(filter(None, (ctx.store.team_code(t) for t in principal.team_ids))))
    )
    parts = [
        ("Yang berjalan baik", body.went_well),
        ("Kendala", body.obstacles),
        ("Pelajaran", body.lessons),
        ("Rekomendasi untuk kegiatan berikutnya", body.recommendations),
    ]
    lines = [
        f"Close out note: {_clean(body.activity)}",
        f"Periode: {_clean(body.period)}",
        f"Tim: {team or 'belum ditentukan'}",
        f"Disusun: {_long_date(ctx.clock())}",
        "",
        "Ringkasan hasil",
        _clean(body.result)[: _LINE * 3],
    ]
    trimmed = 0
    for heading, text in parts:
        items = _items(text or "")
        trimmed += max(0, len(items) - CLOSE_OUT_ITEMS)
        lines += ["", heading, *([f"- {i}" for i in items[:CLOSE_OUT_ITEMS]] or ["- Belum diisi."])]
    lines += [
        "",
        "Catatan SAVI: format satu lembar ini usulan dan menunggu penetapan format baku. "
        + (f"{trimmed} butir dipotong agar muat satu lembar. " if trimmed else "")
        + "Periksa sebelum diajukan ke Basis Pengetahuan.",
    ]
    return _draft("CLOSE_OUT_NOTE", "Draf close out note", lines, counts={"trimmed": trimmed})


class DocumentSummaryInput(ApiModel):
    knowledge_id: UUID


SUMMARY_SECTIONS: Final = 8


def _first_sentence(text: str, limit: int = 240) -> str:
    flat = " ".join(text.split())
    end = re.search(r"(?<=[.!?])\s", flat)
    sentence = flat[: end.start()] if end else flat
    return sentence if len(sentence) <= limit else sentence[: limit - 1].rstrip() + "…"


def build_document_summary(
    body: DocumentSummaryInput, ctx: Ctx, principal: Principal
) -> dict[str, Any]:
    """Summary of a knowledge entry the caller may read, quoting its own sections only.

    Unreadable entries answer 404, and sections above the caller's clearance never appear,
    exactly as on the knowledge page (BR-20, AUD-02).
    """
    entry = readable_or_404(ctx, principal, KnowledgeEntry, body.knowledge_id, "Knowledge")
    view = _detail_view(ctx, principal, entry)
    # A section that reads like an instruction to an AI is left out, as SAVI's answers do:
    # a summary must not carry a planted command into a memo or report.
    sections = [s for s in view["sections"] if not is_instruction_like(s["content"])]
    withheld = len(view["sections"]) - len(sections)
    shown = sections[:SUMMARY_SECTIONS]
    lines = [
        f"Draf ringkasan dokumen: {entry.title}",
        f"Jenis: {_KNOWLEDGE_TYPE.get(entry.knowledge_type, entry.knowledge_type)}",
        f"Tim pemilik: {ctx.store.team_code(entry.owner_team_id) or '-'}",
        f"Tingkat informasi: {_CLASSIFICATION.get(entry.classification_code, '-')}",
        f"Diperbarui: {_long_date(entry.updated_at.date())}",
        "",
        "Ringkasan",
        _clean(entry.summary) or "Dokumen belum memiliki ringkasan.",
        "",
        "Pokok isi",
    ]
    for section in shown:
        label = (section["sectionLabel"] or f"Bagian {section['index'] + 1}").strip()
        lines.append(f"- {label}: {_first_sentence(section['content'])}")
    if not shown:
        lines.append("- Isi dokumen belum tersedia untuk diringkas.")
    elif len(sections) > len(shown):
        lines.append(f"- dan {len(sections) - len(shown)} bagian lain di dokumen sumber")
    if withheld:
        lines.append(
            f"- {withheld} bagian tidak diringkas karena berisi kalimat perintah "
            "yang mencurigakan; "
            "laporkan ke pemilik dokumen"
        )
    lines += [
        "",
        "Catatan: ringkasan disusun SAVI dari isi dokumen sumber yang boleh Anda baca, tanpa "
        "menambah informasi. Rujuk dokumen sumber sebelum dipakai.",
    ]
    return _draft(
        "DOCUMENT_SUMMARY",
        "Draf ringkasan dokumen",
        lines,
        sources=[{"type": "KNOWLEDGE", "id": str(entry.id), "title": entry.title}],
        counts={"sections": len(sections), "sectionsShown": len(shown), "withheld": withheld},
    )


_TaskPrincipal = Annotated[
    Principal, Depends(require("hermes:query", "work:read", resource="savi_task"))
]


def _audited(ctx: Ctx, principal: Principal, draft: dict[str, Any]) -> dict[str, Any]:
    with ctx.store.transaction():
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="SAVI_TASK_DRAFTED",
            entity_type="savi_task",
            detail={"kind": draft["kind"], "draftId": draft["draftId"], **draft["counts"]},
        )
    return envelope(draft)


@router.post("/savi/tasks/meeting-notes", status_code=201, summary="Draft meeting notes")
def create_meeting_notes(
    body: MeetingNotesInput, ctx: Ctx, principal: _TaskPrincipal
) -> dict[str, Any]:
    return _audited(ctx, principal, build_meeting_notes(body))


@router.post("/savi/tasks/memo", status_code=201, summary="Draft an official memo or letter")
def create_memo(body: MemoInput, ctx: Ctx, principal: _TaskPrincipal) -> dict[str, Any]:
    return _audited(ctx, principal, build_memo(body, ctx.clock()))


@router.post("/savi/tasks/close-out-note", status_code=201, summary="Draft a close out note")
def create_close_out_note(
    body: CloseOutNoteInput, ctx: Ctx, principal: _TaskPrincipal
) -> dict[str, Any]:
    return _audited(ctx, principal, build_close_out_note(body, ctx, principal))


@router.post(
    "/savi/tasks/document-summary", status_code=201, summary="Draft a summary of a document"
)
def create_document_summary(
    body: DocumentSummaryInput,
    ctx: Ctx,
    principal: Annotated[
        Principal,
        Depends(require("hermes:query", "work:read", "knowledge:read", resource="savi_task")),
    ],
) -> dict[str, Any]:
    return _audited(ctx, principal, build_document_summary(body, ctx, principal))


DOCX_MEDIA_TYPE: Final = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
MAX_EXPORT_CHARS: Final = 20_000
# Characters Word's XML cannot hold (control characters other than tab and line breaks).
_XML_UNSAFE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


class WordExport(ApiModel):
    draft_id: str = Field(pattern=r"^[0-9a-f-]{36}$")
    kind: TaskKind
    text: str = Field(min_length=1, max_length=MAX_EXPORT_CHARS)


def render_docx(text: str) -> bytes:
    """Word file from the employee-approved text: first line as title, "- " lines as bullets,
    short lines without a colon as section headings, everything else as plain paragraphs.
    Memos and letters use render_letter_docx instead."""
    lines = [_XML_UNSAFE.sub("", line).rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    document = Document()
    normal = document.styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(11)
    for name in ("Heading 1", "Heading 2"):  # DSUN navy instead of Word's default blue
        heading = document.styles[name]
        heading.font.name = "Aptos Display"
        heading.font.color.rgb = RGBColor(0x0D, 0x2E, 0x5E)
    document.core_properties.author = "SUNOVATE - SAVI AI"
    document.core_properties.title = lines[0][:200] if lines else "Draf SAVI"
    first = True
    for line in lines:
        if not line.strip():
            continue
        if first:
            document.add_heading(line.strip(), level=1)
            first = False
        elif line.lstrip().startswith("- "):
            document.add_paragraph(line.lstrip()[2:], style="List Bullet")
        elif len(line) <= 60 and ":" not in line:
            document.add_heading(line.strip(), level=2)
        else:
            document.add_paragraph(line.strip())
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


_LETTER_FIELD = re.compile(r"^(Yth\.|Dari|Nomor|Sifat|Lampiran|Hal|Tanggal)\s*:\s*(.*)$")
_NUMBERED = re.compile(r"^\s*\d+[.)]\s+")
SIGNATURE_INDENT: Final = Cm(9)


def _rule_below(paragraph: Any) -> None:
    """Thin line under the memo heading block, as on printed nota dinas."""
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for key, value in (("w:val", "single"), ("w:sz", "6"), ("w:space", "1"), ("w:color", "000000")):
        bottom.set(qn(key), value)
    borders.append(bottom)
    paragraph._p.get_or_add_pPr().append(borders)


def render_letter_docx(text: str) -> bytes:
    """Word file of an approved memo or letter, laid out like a signed official letter.

    The title is bold and centred; the Yth./Dari/Nomor/Sifat/Lampiran/Hal/Tanggal lines become a
    borderless table so the colons line up; numbered points become a Word numbered list; blank
    lines become spacing; the block from "Demikian" to the sender sits on the right half with room
    to sign; SAVI's reminder stays small and italic so the employee notices and removes it.
    """
    lines = [_XML_UNSAFE.sub("", line).rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    document = Document()
    normal = document.styles["Normal"]
    normal.font.name = "Aptos"
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(4)
    document.core_properties.author = "SUNOVATE - SAVI AI"
    document.core_properties.title = lines[0][:200] if lines else "Draf SAVI"

    index = 0
    while index < len(lines) and not lines[index].strip():
        index += 1
    if index < len(lines):
        title = document.add_paragraph()
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        title.paragraph_format.space_after = Pt(14)
        run = title.add_run(lines[index].strip())
        run.bold = True
        run.font.size = Pt(14)
        index += 1

    fields: list[tuple[str, str]] = []
    while index < len(lines) and (found := _LETTER_FIELD.match(lines[index].strip())):
        fields.append((found.group(1), found.group(2)))
        index += 1
    if fields:
        table = document.add_table(rows=len(fields), cols=3)
        # Fixed widths in both the grid and every cell; Word and LibreOffice otherwise split
        # the page into equal thirds and push the values far from their colons.
        table.autofit = False
        for column, width in zip(table.columns, (Cm(2.8), Cm(0.5), Cm(12.7)), strict=True):
            column.width = width
        for row, (label, value) in zip(table.rows, fields, strict=True):
            for cell, content, width in zip(
                row.cells, (label, ":", value), (Cm(2.8), Cm(0.5), Cm(12.7)), strict=True
            ):
                cell.width = width
                cell.paragraphs[0].text = content
                cell.paragraphs[0].paragraph_format.space_after = Pt(2)
        separator = document.add_paragraph()
        separator.paragraph_format.space_after = Pt(12)
        _rule_below(separator)

    gap = False
    signing = False
    for position, line in enumerate(lines[index:], start=index):
        stripped = line.strip()
        if not stripped:
            gap = True
            continue
        if stripped.startswith("Catatan SAVI"):
            note = document.add_paragraph()
            note.paragraph_format.space_before = Pt(24)
            run = note.add_run(stripped)
            run.italic = True
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(0x6B, 0x72, 0x80)
            gap = False
            continue
        if _NUMBERED.match(stripped):
            paragraph = document.add_paragraph(_NUMBERED.sub("", stripped), style="List Number")
        else:
            paragraph = document.add_paragraph(stripped)
        if stripped.startswith("Demikian"):
            signing = True
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        elif signing:
            paragraph.paragraph_format.left_indent = SIGNATURE_INDENT
            following = next(
                (later.strip() for later in lines[position + 1 :] if later.strip()), ""
            )
            if not following or following.startswith("Catatan SAVI"):
                # Last line of the signature block: the sender, below room for a signature.
                paragraph.paragraph_format.space_before = Pt(48)
                gap = False
        elif not _NUMBERED.match(stripped):
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        if gap:
            paragraph.paragraph_format.space_before = max(
                paragraph.paragraph_format.space_before or Pt(0), Pt(10)
            )
        gap = False
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


@router.post("/savi/tasks/documents/word", summary="Word file of an employee-approved draft")
def export_word(
    body: WordExport,
    ctx: Ctx,
    principal: Annotated[
        Principal, Depends(require("hermes:query", "work:read", resource="savi_task"))
    ],
) -> Response:
    """Built on the fly from the text the employee approved; nothing is stored on the server."""
    content = render_letter_docx(body.text) if body.kind == "MEMO" else render_docx(body.text)
    with ctx.store.transaction():
        ctx.store.audit(
            actor_user_id=principal.user_id,
            action="SAVI_TASK_EXPORTED",
            entity_type="savi_task",
            detail={
                "kind": body.kind,
                "draftId": body.draft_id,
                "format": "DOCX",
                "characters": len(body.text),
            },
        )
    filename = f"SUNOVATE-{_FILENAMES[body.kind]}-{ctx.clock():%Y%m%d}.docx"
    return Response(
        content,
        media_type=DOCX_MEDIA_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )
