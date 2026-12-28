"""Deterministic SIMULATED_DATA dataset.

Every record is fictional and labelled `SIMULATED_DATA`. No real SUN figures,
official documents, personal data, job titles, or approval chains are included.
Team codes and names follow the session brief; team descriptions follow the
proposal deck v2.4/v2.5 slide 10 and remain NEEDS_MENTOR_VALIDATION. MONEV was added
as the seventh pilot team after the 6 Oct 2026 meeting (project lead, OQ-02). SUN Tematik
and MONEV have no seeded records; SUN Tematik has no invented function (OQ-01).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, fields, is_dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any
from uuid import UUID, uuid5

from ..authz.catalog import PERMISSIONS, ROLE_PERMISSIONS, ROLES
from ..secure.vault import SIMULATED_SECURE_DOCUMENTS, secure_document_id
from .records import (
    ApprovalRequest,
    AuditLog,
    DataClassification,
    DataQualityIssue,
    DocumentChunk,
    DocumentReference,
    DocumentVersion,
    FollowUp,
    KnowledgeEntry,
    Milestone,
    PendingMatter,
    Permission,
    RegulationRelation,
    Role,
    SecureDocumentReader,
    Task,
    Team,
    TeamMembership,
    User,
    UserRole,
    WorkOutput,
)

_NAMESPACE = UUID("5a9f3c1e-7d2b-4e8a-9c6f-0b1d2e3f4a5b")
SEED_TIME = datetime(2026, 9, 21, 8, 0, tzinfo=UTC)
REFERENCE_DATE = date(2026, 10, 1)


def sid(key: str) -> UUID:
    """Stable UUID for a dataset key, identical across store and database seed."""
    return uuid5(_NAMESPACE, key)


@dataclass
class Dataset:
    classifications: list[DataClassification] = field(default_factory=list)
    teams: list[Team] = field(default_factory=list)
    roles: list[Role] = field(default_factory=list)
    permissions: list[Permission] = field(default_factory=list)
    role_permissions: list[tuple[UUID, UUID]] = field(default_factory=list)
    users: list[User] = field(default_factory=list)
    memberships: list[TeamMembership] = field(default_factory=list)
    user_roles: list[UserRole] = field(default_factory=list)
    knowledge: list[KnowledgeEntry] = field(default_factory=list)
    documents: list[DocumentReference] = field(default_factory=list)
    versions: list[DocumentVersion] = field(default_factory=list)
    chunks: list[DocumentChunk] = field(default_factory=list)
    work_outputs: list[WorkOutput] = field(default_factory=list)
    tasks: list[Task] = field(default_factory=list)
    milestones: list[Milestone] = field(default_factory=list)
    pending_matters: list[PendingMatter] = field(default_factory=list)
    follow_ups: list[FollowUp] = field(default_factory=list)
    approvals: list[ApprovalRequest] = field(default_factory=list)
    data_quality_issues: list[DataQualityIssue] = field(default_factory=list)
    audit_logs: list[AuditLog] = field(default_factory=list)
    secure_readers: list[SecureDocumentReader] = field(default_factory=list)
    regulation_relations: list[RegulationRelation] = field(default_factory=list)


_CLASSIFICATIONS = [
    ("PUBLIC", 0, "Publik", "Boleh dibuka publik, misalnya regulasi yang telah diundangkan."),
    ("INTERNAL", 1, "Internal", "Internal Direktorat SUN/DJPPR."),
    ("RESTRICTED", 2, "Terbatas", "Terbatas pada tim pemilik atau penerima yang ditunjuk."),
    ("CONFIDENTIAL", 3, "Sangat terbatas", "Tidak diproses SAVI AI pada pengembangan."),
]

_TEAMS = [
    (
        "PPSUN",
        "Pengelolaan Portofolio SUN",
        "Portofolio, transaksi SUN, pelaporan, dan dokumen transaksi.",
        "NEEDS_MENTOR_VALIDATION",
    ),
    (
        "AKPSUN",
        "Analisis Keuangan dan Pasar SUN",
        "Analisis keuangan, fiskal, pasar SUN, pricing, dan dukungan analisis.",
        "NEEDS_MENTOR_VALIDATION",
    ),
    (
        "PSUN",
        "Peraturan SUN",
        "Kepatuhan, pemrosesan regulasi, kajian hukum, dan dukungan penyusunan peraturan.",
        "NEEDS_MENTOR_VALIDATION",
    ),
    (
        "PPPSUN",
        "Pengembangan dan Pendalaman Pasar SUN",
        "Kelembagaan pasar, basis investor, strategi pemasaran, layanan publik, dan edukasi.",
        "NEEDS_MENTOR_VALIDATION",
    ),
    (
        "DHTV",
        "Dokumen Hukum Transaksi Valas",
        "Dokumen hukum transaksi valas dan engagement letter.",
        "NEEDS_MENTOR_VALIDATION",
    ),
    (
        "SUN_TEMATIK",
        "SUN Tematik",
        "Fungsi, produk pengetahuan, dan proses menunggu konfirmasi mentor.",
        "OPEN_QUESTION",
    ),
    (
        "MONEV",
        "Monitoring dan Evaluasi",
        "Kepatuhan dan kewajiban pihak ketiga terkait Surat Utang Negara.",
        "NEEDS_MENTOR_VALIDATION",
    ),
]

# email local part, display name, role, team code (None = all teams via scope), clearance
_USERS = [
    ("sim.admin", "Admin Simulasi", "system_admin", None, "INTERNAL"),
    (
        "sim.coordinator",
        "Koordinator Pengetahuan Simulasi",
        "knowledge_coordinator",
        None,
        "RESTRICTED",
    ),
    ("sim.lead.psun", "Ketua Tim Simulasi PSUN", "team_lead", "PSUN", "RESTRICTED"),
    ("sim.lead.ppsun", "Ketua Tim Simulasi PPSUN", "team_lead", "PPSUN", "INTERNAL"),
    ("sim.lead.pppsun", "Ketua Tim Simulasi PPPSUN", "team_lead", "PPPSUN", "INTERNAL"),
    (
        "sim.owner.ppsun",
        "Pemilik Pengetahuan Simulasi PPSUN",
        "knowledge_owner",
        "PPSUN",
        "INTERNAL",
    ),
    ("sim.reviewer.akpsun", "Pemeriksa Simulasi AKPSUN", "reviewer", "AKPSUN", "INTERNAL"),
    ("sim.staff.pppsun", "Staf Simulasi PPPSUN", "staff", "PPPSUN", "INTERNAL"),
    ("sim.auditor", "Auditor Simulasi", "auditor", None, "RESTRICTED"),
    ("sim.readonly.dhtv", "Pembaca Simulasi DHTV", "read_only", "DHTV", "INTERNAL"),
]

# Periodic review dates for the demo (DEC-20261208-01, DEC-20261218-01): K1 (shared with the
# directorate) and K2 (PPSUN only) are past their date and K5 (PPPSUN) falls due soon after the
# reference date, so every demo account sees both tags; the rest have no date yet.
_REVIEW_DATES: dict[str, date] = {
    "K1": date(2026, 9, 25),
    "K2": date(2026, 9, 30),
    "K5": date(2026, 10, 20),
}

# key, team, type, classification, sharing, status, title, summary, chunks[(section, text)]
_KNOWLEDGE: list[tuple[str, str, str, str, str, str, str, str, list[tuple[str, str]]]] = [
    (
        "K1",
        "PSUN",
        "SOP",
        "INTERNAL",
        "DIRECTORATE",
        "PUBLISHED",
        "SIMULASI - SOP Registrasi Metadata Dokumen Pengetahuan",
        "Contoh prosedur pendaftaran metadata dokumen ke Basis Pengetahuan.",
        [
            (
                "Langkah 1",
                "Setiap dokumen yang didaftarkan ke Basis Pengetahuan wajib memiliki "
                "metadata tim pemilik, klasifikasi data, label versi, dan lokasi dokumen pada "
                "penyimpanan yang ditetapkan. Berkas resmi tidak diunggah ke basis data SUNOVATE.",
            ),
            (
                "Langkah 2",
                "Pengelola pengetahuan memeriksa kelengkapan metadata sebelum entri "
                "diajukan untuk review. Entri tanpa klasifikasi atau tanpa pemilik dikembalikan "
                "ke status draf.",
            ),
            (
                "Langkah 3",
                "Sidik berkas SHA-256 dicatat untuk setiap versi dokumen agar pemasukan "
                "berkas yang sama dapat dicegah.",
            ),
            (
                "Daftar periksa materi SUN",
                "Untuk materi keuangan SUN, periksa juga: judul dan topik yang dibahas; nama "
                "produk atau seri, misalnya ORI atau SBR; sumber resmi atau memorandum informasi "
                "yang menjadi dasar; tanggal publikasi dan tanggal terakhir diperiksa; kupon, "
                "tenor, jadwal pembayaran, jatuh tempo, dan ketentuan pencairan; serta nama atau "
                "unit penanggung jawab validasi materi.",
            ),
        ],
    ),
    (
        "K2",
        "PPSUN",
        "PLAYBOOK",
        "INTERNAL",
        "TEAM",
        "PUBLISHED",
        "SIMULASI - Playbook Penyusunan Close Out Note",
        "Contoh struktur close out note untuk kegiatan tim.",
        [
            (
                "Tujuan",
                "Close out note merangkum kondisi pelaksanaan kegiatan, kendala, lesson "
                "learned, dan implikasi untuk kegiatan berikutnya. Contoh ini sepenuhnya simulasi.",
            ),
            (
                "Struktur",
                "Struktur close out note terdiri atas ringkasan kegiatan, kendala yang "
                "dihadapi, lesson learned, serta tindak lanjut beserta pemiliknya.",
            ),
        ],
    ),
    (
        "K3",
        "DHTV",
        "LESSON_LEARNED",
        "RESTRICTED",
        "TEAM",
        "PUBLISHED",
        "SIMULASI - Lesson Learned Koordinasi Review Dokumen Hukum",
        "Contoh lesson learned berklasifikasi terbatas.",
        [
            (
                "Pembelajaran",
                "Review dokumen hukum transaksi valas perlu dijadwalkan lebih awal "
                "agar tim memiliki waktu memeriksa perubahan draf. Isi ini adalah contoh simulasi.",
            ),
        ],
    ),
    (
        "K4",
        "AKPSUN",
        "STUDY",
        "INTERNAL",
        "TEAM",
        "DRAFT",
        "SIMULASI - Kerangka Kajian Analisis Pasar (Draf)",
        "Draf kerangka kajian yang belum ditinjau.",
        [
            (
                "Kerangka",
                "Kerangka kajian analisis pasar memuat latar belakang, metodologi, "
                "sumber data, dan kesimpulan. Draf ini belum ditinjau dan tidak boleh dipakai "
                "SAVI AI.",
            ),
        ],
    ),
    (
        "K5",
        "PPPSUN",
        "REFERENCE",
        "INTERNAL",
        "DIRECTORATE",
        "PUBLISHED",
        "SIMULASI - Catatan Materi Edukasi SUN Ritel",
        "Contoh catatan materi edukasi internal.",
        [
            (
                "Ringkasan",
                "Materi edukasi Surat Utang Negara (SUN) ritel menjelaskan pengertian dan tujuan "
                "penerbitan SUN, serta karakteristik produk investasi ritel seperti Obligasi "
                "Negara Ritel (ORI) dan Savings Bond Ritel (SBR). Pembahasan mencakup perbedaan "
                "kupon tetap (fixed rate) dan kupon mengambang dengan batas minimal (floating "
                "with floor), mekanisme pembayaran kupon, jangka waktu, ketentuan perdagangan "
                "atau pencairan sebelum jatuh tempo, serta manfaat dan risiko investasi. "
                "Informasi mengenai setiap seri produk harus mengacu pada memorandum informasi "
                "dan regulasi resmi yang berlaku.",
            ),
            (
                "Lampiran",
                "Sebelum materi edukasi SUN ritel dipakai, cocokkan seri produk, kupon, tenor, dan "
                "tanggalnya dengan memorandum informasi seri tersebut, lalu tuliskan tanggal "
                "terakhir diperiksa dan unit yang memvalidasinya.",
            ),
        ],
    ),
    (
        "K6",
        "PSUN",
        "DECISION_RECORD",
        "CONFIDENTIAL",
        "TEAM",
        "PUBLISHED",
        "SIMULASI - Catatan Keputusan Terbatas",
        "Contoh catatan sangat terbatas untuk menguji batas klasifikasi.",
        [
            (
                "Catatan",
                "Catatan keputusan ini memiliki klasifikasi sangat terbatas untuk "
                "menguji batas akses. Tidak ada pengguna simulasi dengan batas akses setara.",
            ),
        ],
    ),
    (
        "K7",
        "PPSUN",
        "SOP",
        "INTERNAL",
        "TEAM",
        "IN_REVIEW",
        "SIMULASI - SOP Pencatatan Tindak Lanjut Rapat",
        "Contoh SOP yang sedang menunggu persetujuan publikasi.",
        [
            (
                "Langkah",
                "Setiap tindak lanjut rapat dicatat dengan pemilik, tenggat, dan status "
                "sehingga dapat dipantau pada monitoring kerja.",
            ),
        ],
    ),
    (
        "K8",
        "PSUN",
        "REGULATION",
        "PUBLIC",
        "DIRECTORATE",
        "PUBLISHED",
        "SIMULASI - Contoh Entri Metadata Regulasi",
        "Contoh struktur metadata regulasi tanpa isi peraturan resmi.",
        [
            (
                "Metadata",
                "Entri regulasi menyimpan nomor, judul, tanggal berlaku, status "
                "berlaku, dan relasi perubahan antarperaturan. Contoh ini tidak memuat isi "
                "peraturan resmi.",
            ),
            (
                "Contoh rujukan SUN",
                "Contoh dokumen regulasi yang dapat dijadikan rujukan pengetahuan SUN adalah "
                "Undang-Undang Nomor 24 Tahun 2002 tentang Surat Utang Negara, yang diubah dengan "
                "Undang-Undang Nomor 4 Tahun 2023. Catat nomor dan tahun, judul resmi, tanggal "
                "penetapan atau pengundangan, status keberlakuan, serta hubungan dengan peraturan "
                "perubahannya. Isi dan status regulasi harus diverifikasi melalui sumber resmi "
                "sebelum dicatat.",
            ),
        ],
    ),
    # Stored in full and readable by SAVI AI, but not downloadable (mentor, DEC-20261223-02).
    (
        "K9",
        "PSUN",
        "PLAYBOOK",
        "RESTRICTED",
        "TEAM",
        "PUBLISHED",
        "SIMULASI - Juknis Penetapan Hasil Lelang",
        "Contoh petunjuk teknis rapat penetapan hasil lelang. Bukan juknis resmi.",
        [
            (
                "Persiapan rapat penetapan",
                "Sebelum rapat penetapan hasil lelang, petugas menyiapkan rekap penawaran yang "
                "masuk, memeriksa kelengkapannya, dan menandai selisih yang ditemukan.",
            ),
            (
                "Rapat penetapan",
                "Peserta rapat membahas rekap penawaran, lalu pejabat yang berwenang menetapkan "
                "hasil lelang. Hasil dan alasannya dituangkan dalam notulen rapat.",
            ),
            (
                "Setelah penetapan",
                "Hasil lelang yang sudah ditetapkan diumumkan melalui kanal resmi. Tim menyusun "
                "close out note sebagai bahan pembelajaran.",
            ),
        ],
    ),
    # General SUN material asked for in the content review of 2026-12-23. No figures of any series.
    (
        "K11",
        "PPPSUN",
        "REFERENCE",
        "INTERNAL",
        "DIRECTORATE",
        "PUBLISHED",
        "SIMULASI - Mengenal Surat Utang Negara",
        "Contoh materi umum tentang tujuan, jenis, dan peran SUN dalam APBN.",
        [
            (
                "Pengertian dan tujuan",
                "Surat Utang Negara (SUN) adalah surat berharga berupa pengakuan utang yang "
                "pembayaran bunga dan pokoknya dijamin oleh negara. Tujuan penerbitan SUN adalah "
                "membiayai defisit APBN, menutup kekurangan kas jangka pendek, dan mengelola "
                "portofolio utang negara.",
            ),
            (
                "Jenis SUN",
                "SUN terdiri atas Surat Perbendaharaan Negara, yang berjangka waktu sampai dengan "
                "12 bulan, dan Obligasi Negara, yang berjangka waktu lebih dari 12 bulan. SUN "
                "ritel dijual kepada investor individu, contohnya ORI dan SBR.",
            ),
            (
                "Peran dalam APBN",
                "Bila belanja negara lebih besar daripada pendapatannya, penerbitan SUN menjadi "
                "salah satu sumber pembiayaan defisit APBN. Pembayaran bunga dan pokoknya "
                "dianggarkan dalam APBN.",
            ),
        ],
    ),
    (
        "K12",
        "PPPSUN",
        "REFERENCE",
        "INTERNAL",
        "DIRECTORATE",
        "PUBLISHED",
        "SIMULASI - Karakteristik ORI dan SBR",
        "Contoh materi umum tentang perbedaan ORI dan SBR.",
        [
            (
                "ORI",
                "Obligasi Negara Ritel (ORI) memiliki kupon tetap sampai jatuh tempo. ORI dapat "
                "diperdagangkan di pasar sekunder setelah masa kepemilikan minimum berakhir, "
                "sesuai ketentuan seri.",
            ),
            (
                "SBR",
                "Savings Bond Ritel (SBR) memiliki kupon mengambang dengan batas minimal, sehingga "
                "kupon mengikuti suku bunga acuan tetapi tidak turun di bawah batas itu. SBR tidak "
                "dapat diperdagangkan di pasar sekunder. Pencairan sebagian sebelum jatuh tempo "
                "(early redemption) mengikuti ketentuan seri.",
            ),
            (
                "Perbedaan kupon, tenor, dan pencairan",
                "Perbedaan utama ORI dan SBR ada pada jenis kupon dan cara mencairkannya: ORI "
                "dijual di pasar sekunder, sedangkan SBR memakai early redemption. Tenor, jadwal "
                "pembayaran kupon, dan syarat pencairan berbeda untuk tiap seri dan harus dilihat "
                "pada memorandum informasinya.",
            ),
        ],
    ),
    (
        "K13",
        "PPPSUN",
        "REFERENCE",
        "INTERNAL",
        "DIRECTORATE",
        "PUBLISHED",
        "SIMULASI - Manfaat, Risiko, dan Alur Pembelian SUN Ritel",
        "Contoh materi umum untuk calon investor. Bukan rekomendasi investasi.",
        [
            (
                "Manfaat",
                "Manfaat SUN ritel antara lain kupon yang dibayar berkala, pembayaran kupon dan "
                "pokok yang dijamin negara, serta kesempatan ikut membiayai pembangunan.",
            ),
            (
                "Risiko",
                "Risiko investasi SUN ritel meliputi risiko pasar, likuiditas, dan inflasi. Risiko "
                "pasar: harga jual dapat lebih rendah daripada harga beli bila dijual sebelum "
                "jatuh tempo. Risiko likuiditas: investor mungkin sulit mencairkan dana "
                "dengan cepat pada harga wajar. Risiko inflasi: kenaikan harga barang dapat "
                "mengurangi nilai riil kupon dan pokok.",
            ),
            (
                "Alur pembelian",
                "Alur umum pembelian SUN ritel: registrasi di mitra distribusi, pemesanan selama "
                "masa penawaran, pembayaran sebelum batas waktu, lalu penerimaan konfirmasi "
                "kepemilikan. Rincian tiap langkah mengikuti ketentuan seri.",
            ),
        ],
    ),
]

# key, team, title, status, progress, target date, classification
_OUTPUTS = [
    (
        "WO1",
        "PPSUN",
        "SIMULASI - Penyusunan playbook proses bisnis tim",
        "IN_PROGRESS",
        40,
        date(2026, 11, 30),
        "INTERNAL",
    ),
    (
        "WO2",
        "PSUN",
        "SIMULASI - Pemutakhiran metadata repository regulasi",
        "IN_PROGRESS",
        60,
        date(2026, 10, 31),
        "INTERNAL",
    ),
    (
        "WO3",
        "PPPSUN",
        "SIMULASI - Penyusunan materi edukasi internal",
        "NOT_STARTED",
        0,
        date(2026, 12, 15),
        "INTERNAL",
    ),
    (
        "WO4",
        "DHTV",
        "SIMULASI - Inventarisasi template dokumen hukum",
        "IN_PROGRESS",
        20,
        date(2026, 11, 10),
        "RESTRICTED",
    ),
    (
        "WO5",
        "AKPSUN",
        "SIMULASI - Penyusunan kerangka kajian internal",
        "IN_PROGRESS",
        30,
        date(2026, 12, 20),
        "INTERNAL",
    ),
]

_TASKS = [
    (
        "T1",
        "WO2",
        "SIMULASI - Validasi status berlaku entri regulasi",
        "IN_PROGRESS",
        "HIGH",
        50,
        date(2026, 9, 28),
    ),
    (
        "T2",
        "WO1",
        "SIMULASI - Kumpulkan masukan langkah kerja",
        "WAITING_INTERNAL",
        "NORMAL",
        30,
        date(2026, 10, 1),
    ),
    (
        "T3",
        "WO1",
        "SIMULASI - Susun draf FAQ playbook",
        "IN_PROGRESS",
        "NORMAL",
        20,
        date(2026, 10, 5),
    ),
    (
        "T4",
        "WO3",
        "SIMULASI - Susun kerangka materi edukasi",
        "NOT_STARTED",
        "LOW",
        0,
        date(2026, 11, 15),
    ),
    (
        "T5",
        "WO2",
        "SIMULASI - Inventarisasi entri regulasi",
        "COMPLETED",
        "NORMAL",
        100,
        date(2026, 9, 20),
    ),
    (
        "T6",
        "WO4",
        "SIMULASI - Petakan template yang berlaku",
        "IN_PROGRESS",
        "HIGH",
        25,
        date(2026, 10, 3),
    ),
    (
        "T7",
        "WO5",
        "SIMULASI - Tentukan struktur kajian",
        "ON_HOLD",
        "NORMAL",
        10,
        date(2026, 10, 20),
    ),
]


def _checksum(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def build_dataset(anchor: date | None = None) -> Dataset:
    """The SIMULATED_DATA dataset, dated around REFERENCE_DATE or, with ``anchor``, around that day.

    Every seed date is written relative to REFERENCE_DATE (2026-10-01), the date tests freeze the
    clock at. A running demo passes today's date, and every date and timestamp moves by the same
    number of days, so deadlines, milestones and review dates keep their mix of overdue, due soon
    and on track instead of all turning overdue as the calendar advances (DEC-20261218-01).
    """
    ds = _build()
    if anchor is not None and anchor != REFERENCE_DATE:
        _shift_dates(ds, anchor - REFERENCE_DATE)
    return ds


def _shift_dates(ds: Dataset, delta: timedelta) -> None:
    for group in fields(ds):
        for record in getattr(ds, group.name):
            if not is_dataclass(record):
                continue
            for item in fields(record):
                value = getattr(record, item.name)
                if isinstance(value, date):  # datetime is a date too
                    object.__setattr__(record, item.name, value + delta)


def _add_regulation_relations(
    ds: Dataset, team_id: UUID, owner: UUID, stamp: dict[str, Any]
) -> None:
    """K10 and three relations around K8 (DEC-20261221-02).

    K10 partly revokes K8, modelled on PMK 111/2024 Pasal 30 partly revoking PMK 168/2019; K1
    implements K8; K9 refers to K8, so readers outside PSUN see that relation
    hidden. SIMULATED_DATA: none of these is an official regulation.
    """
    k10 = KnowledgeEntry(
        id=sid("knowledge:K10"),
        title="SIMULASI - Contoh Peraturan Pengganti Sebagian",
        knowledge_type="REGULATION",
        summary=(
            "Contoh entri regulasi untuk memperagakan pencabutan sebagian. Bukan peraturan resmi."
        ),
        lifecycle_status="PUBLISHED",
        sharing_scope="DIRECTORATE",
        owner_team_id=team_id,
        owner_user_id=owner,
        classification_code="PUBLIC",
        version_label="v1.0",
        source_note="Data contoh - bukan peraturan resmi",
        tags=["simulasi"],
        created_by=owner,
        updated_by=owner,
        published_at=SEED_TIME,
        **stamp,
    )
    ds.knowledge.append(k10)
    k8, k1, k9 = sid("knowledge:K8"), sid("knowledge:K1"), sid("knowledge:K9")
    for key, source, target, kind, scope, note in (
        (
            "R1",
            k10.id,
            k8,
            "REVOKES",
            "Pasal 10 ayat (2) (contoh)",
            "Contoh pencabutan sebagian. Status hukum tetap diperiksa pemilik konten.",
        ),
        ("R2", k1, k8, "IMPLEMENTS", None, None),
        ("R3", k9, k8, "REFERENCES", None, None),
    ):
        ds.regulation_relations.append(
            RegulationRelation(
                id=sid(f"relation:{key}"),
                source_entry_id=source,
                target_entry_id=target,
                relation_type=kind,
                scope_text=scope,
                note=note,
                created_by=owner,
                created_at=stamp["created_at"],
                updated_at=stamp["updated_at"],
            )
        )


def _build() -> Dataset:  # noqa: PLR0915 - linear dataset definition
    ds = Dataset()
    stamp: dict[str, Any] = {"created_at": SEED_TIME, "updated_at": SEED_TIME}

    for code, rank, label, desc in _CLASSIFICATIONS:
        ds.classifications.append(
            DataClassification(
                id=sid(f"cls:{code}"), code=code, rank=rank, label=label, description=desc, **stamp
            )
        )

    teams: dict[str, UUID] = {}
    for code, name, desc, validation in _TEAMS:
        teams[code] = sid(f"team:{code}")
        ds.teams.append(
            Team(
                id=teams[code],
                code=code,
                name=name,
                description=desc,
                validation_status=validation,
                **stamp,
            )
        )

    perm_ids = {code: sid(f"perm:{code}") for code in PERMISSIONS}
    ds.permissions = [
        Permission(id=perm_ids[c], code=c, description=d, **stamp) for c, d in PERMISSIONS.items()
    ]
    role_ids = {code: sid(f"role:{code}") for code in ROLES}
    ds.roles = [
        Role(id=role_ids[c], code=c, name=n, description=d, **stamp) for c, (n, d) in ROLES.items()
    ]
    ds.role_permissions = [
        (role_ids[r], perm_ids[p]) for r, perms in ROLE_PERMISSIONS.items() for p in sorted(perms)
    ]

    users: dict[str, UUID] = {}
    for local, name, role, team, clearance in _USERS:
        uid = sid(f"user:{local}")
        users[local] = uid
        ds.users.append(
            User(
                id=uid,
                email=f"{local}@sunovate.local",
                display_name=name,
                clearance_code=clearance,
                **stamp,
            )
        )
        team_id = teams[team] if team else None
        ds.user_roles.append(
            UserRole(
                id=sid(f"ur:{local}"), user_id=uid, role_id=role_ids[role], team_id=team_id, **stamp
            )
        )
        if team_id:
            ds.memberships.append(
                TeamMembership(id=sid(f"tm:{local}"), user_id=uid, team_id=team_id, **stamp)
            )

    owner_by_team = {"PPSUN": users["sim.owner.ppsun"], "PSUN": users["sim.lead.psun"]}
    coordinator = users["sim.coordinator"]
    entries: dict[str, KnowledgeEntry] = {}
    for key, team, ktype, cls, sharing, status, title, summary, chunks in _KNOWLEDGE:
        owner = owner_by_team.get(team, coordinator)
        entry = KnowledgeEntry(
            id=sid(f"knowledge:{key}"),
            title=title,
            knowledge_type=ktype,
            summary=summary,
            lifecycle_status=status,
            sharing_scope=sharing,
            owner_team_id=teams[team],
            owner_user_id=owner,
            classification_code=cls,
            version_label="v1.0",
            source_note="Data contoh - bukan dokumen resmi",
            tags=["simulasi"],
            created_by=owner,
            updated_by=owner,
            published_at=SEED_TIME if status == "PUBLISHED" else None,
            next_review_date=_REVIEW_DATES.get(key),
            download_allowed=key != "K9",
            **stamp,
        )
        entries[key] = entry
        ds.knowledge.append(entry)
        doc_id, ver_id = sid(f"doc:{key}"), sid(f"docver:{key}:1")
        location = f"local://simulated/{key.lower()}.pdf"
        ds.documents.append(
            DocumentReference(
                id=doc_id,
                knowledge_entry_id=entry.id,
                title=title,
                provider_location=location,
                owner_team_id=teams[team],
                owner_user_id=owner,
                classification_code=cls,
                current_version_id=ver_id,
                created_by=owner,
                updated_by=owner,
                **stamp,
            )
        )
        ds.versions.append(
            DocumentVersion(
                id=ver_id,
                document_reference_id=doc_id,
                version_label="v1.0",
                checksum_sha256=_checksum(key + "".join(text for _, text in chunks)),
                size_bytes=None,
                provider_location=location,
                created_by=owner,
                **stamp,
            )
        )
        for index, (section, text) in enumerate(chunks):
            ds.chunks.append(
                DocumentChunk(
                    id=sid(f"chunk:{key}:{index}"),
                    document_version_id=ver_id,
                    knowledge_entry_id=entry.id,
                    chunk_index=index,
                    section_label=section,
                    content=text,
                    **stamp,
                )
            )

    _add_regulation_relations(ds, teams["PSUN"], users["sim.lead.psun"], stamp)

    outputs: dict[str, WorkOutput] = {}
    for key, team, title, status, progress, target, cls in _OUTPUTS:
        outputs[key] = WorkOutput(
            id=sid(f"wo:{key}"),
            title=title,
            description="Data contoh - output contoh.",
            status=status,
            progress=progress,
            target_date=target,
            owner_team_id=teams[team],
            classification_code=cls,
            **stamp,
        )
        ds.work_outputs.append(outputs[key])
    member_by_team = {
        "PPSUN": users["sim.owner.ppsun"],
        "PSUN": users["sim.lead.psun"],
        "PPPSUN": users["sim.staff.pppsun"],
    }
    team_code_by_id = {v: k for k, v in teams.items()}
    for key, wo, title, status, priority, progress, due in _TASKS:
        parent = outputs[wo]
        ds.tasks.append(
            Task(
                id=sid(f"task:{key}"),
                work_output_id=parent.id,
                title=title,
                status=status,
                priority=priority,
                progress=progress,
                due_date=due,
                owner_team_id=parent.owner_team_id,
                classification_code=parent.classification_code,
                assignee_user_id=member_by_team.get(team_code_by_id[parent.owner_team_id]),
                **stamp,
            )
        )
    for key, wo, title, due in [
        ("M1", "WO1", "SIMULASI - Draf playbook siap direviu", date(2026, 10, 31)),
        ("M2", "WO2", "SIMULASI - Metadata regulasi tervalidasi", date(2026, 10, 15)),
        ("M3", "WO4", "SIMULASI - Daftar template final", date(2026, 10, 25)),
    ]:
        parent = outputs[wo]
        ds.milestones.append(
            Milestone(
                id=sid(f"ms:{key}"),
                work_output_id=parent.id,
                title=title,
                due_date=due,
                owner_team_id=parent.owner_team_id,
                classification_code=parent.classification_code,
                **stamp,
            )
        )

    for key, team, title, status, due in [
        (
            "P1",
            "PSUN",
            "SIMULASI - Konfirmasi format metadata status berlaku",
            "OPEN",
            date(2026, 10, 10),
        ),
        (
            "P2",
            "PPPSUN",
            "SIMULASI - Persetujuan kerangka materi edukasi",
            "OPEN",
            date(2026, 10, 2),
        ),
        ("P3", "PPSUN", "SIMULASI - Klarifikasi struktur playbook", "RESOLVED", date(2026, 9, 25)),
    ]:
        ds.pending_matters.append(
            PendingMatter(
                id=sid(f"pm:{key}"),
                title=title,
                description="Data contoh - hal yang perlu ditindaklanjuti.",
                status=status,
                due_date=due,
                owner_team_id=teams[team],
                classification_code="INTERNAL",
                **stamp,
            )
        )
    for key, pm, team, title, due in [
        ("F1", "P1", "PSUN", "SIMULASI - Kirim contoh format kepada reviewer", date(2026, 10, 4)),
        ("F2", "P2", "PPPSUN", "SIMULASI - Lengkapi catatan masukan", date(2026, 9, 30)),
    ]:
        ds.follow_ups.append(
            FollowUp(
                id=sid(f"fu:{key}"),
                pending_matter_id=sid(f"pm:{pm}"),
                title=title,
                due_date=due,
                owner_team_id=teams[team],
                owner_user_id=member_by_team.get(team),
                classification_code="INTERNAL",
                **stamp,
            )
        )

    k7 = entries["K7"]
    ds.approvals.append(
        ApprovalRequest(
            id=sid("approval:K7"),
            request_type="KNOWLEDGE_PUBLICATION",
            target_entity_type="knowledge_entry",
            target_entity_id=k7.id,
            requested_by=users["sim.owner.ppsun"],
            owner_team_id=k7.owner_team_id,
            classification_code=k7.classification_code,
            payload={"knowledgeRevision": k7.revision},
            **stamp,
        )
    )

    ds.data_quality_issues.append(
        DataQualityIssue(
            id=sid("dq:K7"),
            entity_type="knowledge_entry",
            entity_id=k7.id,
            issue_type="MISSING_EFFECTIVE_DATE",
            severity="LOW",
            description="Data contoh - tanggal berlaku belum diisi.",
            owner_team_id=k7.owner_team_id,
            classification_code="INTERNAL",
            **stamp,
        )
    )
    ds.data_quality_issues.append(
        DataQualityIssue(
            id=sid("dq:K8"),
            entity_type="knowledge_entry",
            entity_id=entries["K8"].id,
            issue_type="SOURCE_REFERENCE_PLACEHOLDER",
            severity="MEDIUM",
            description="Data contoh - lokasi sumber masih placeholder lokal.",
            owner_team_id=entries["K8"].owner_team_id,
            classification_code="PUBLIC",
            **stamp,
        )
    )
    # Initial RAHASIA reader grants (ADR-020); the sealed content stays in the vault.
    for spec in SIMULATED_SECURE_DOCUMENTS:
        document_id = secure_document_id(spec.slug)
        for local in spec.reader_locals:
            ds.secure_readers.append(
                SecureDocumentReader(
                    id=sid(f"secure-reader:{spec.slug}:{local}"),
                    document_id=document_id,
                    user_id=users[local],
                    granted_by=None,
                    **stamp,
                )
            )

    return ds
