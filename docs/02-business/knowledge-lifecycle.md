# Siklus Hidup Knowledge

**Status:** PROPOSED
**Last Updated:** 2026-12-28

## Purpose

Dokumen ini memetakan siklus knowledge pada Proposal v2.4 ke status data `lifecycle_status` di SUNOVATE, sehingga perilaku sistem pada setiap tahap jelas bagi pengembang, reviewer, dan mentor.

## Confirmed Information

- **CONFIRMED**: Proposal v2.4 menguraikan siklus knowledge enam tahap: Tangkap, Validasi, Organisasikan, Temukan, Gunakan, Pelajari (sumber: Proposal v2.4, slide 6). Status isi deck adalah usulan.
- **CONFIRMED**: Tujuan SUNOVATE mencakup menjaga institutional memory Dit. SUN dan pencarian dokumen, regulasi, kajian, SOP, playbook, lesson learned, bahan rapat, dan arsip (sumber: brief sesi 2026-10-01).

## Enam Tahap Siklus

```mermaid
flowchart LR
    A["Tangkap"] --> B["Validasi"]
    B --> C["Organisasikan"]
    C --> D["Temukan"]
    D --> E["Gunakan"]
    E --> F["Pelajari"]
    F -->|"perbaikan / versi baru"| A
```

## Pemetaan Tahap ke Sistem

| Tahap | Perilaku sistem | Status data | Permission terkait | Status |
|---|---|---|---|---|
| Tangkap | Pengguna membuat entri knowledge dan mendaftarkan referensi dokumen (file tetap di luar sistem) | `DRAFT` | `knowledge:create`, `document:create` | PROPOSED |
| Validasi | Pemilik mengajukan review; reviewer memeriksa isi, metadata, dan klasifikasi; perubahan dapat diminta | `IN_REVIEW`, kembali ke `DRAFT` bila perlu perubahan | `knowledge:submit`, `knowledge:review`, `approval:decide` | PROPOSED |
| Organisasikan | Melengkapi tipe knowledge, tag, klasifikasi, `sharing_scope`, dan relasi regulasi | Berlangsung pada `DRAFT`/`IN_REVIEW` | `knowledge:update` | PROPOSED |
| Temukan | Knowledge yang disetujui masuk pencarian default | `PUBLISHED` | `knowledge:publish` (melalui approval), `search:query` | PROPOSED |
| Gunakan | Knowledge dikutip Hermes dengan sitasi dan dipakai pengguna | `PUBLISHED` | `hermes:query`, `knowledge:read` | PROPOSED |
| Pelajari | Umpan balik Hermes, isu kualitas data, lesson learned, dan versi pengganti | `PUBLISHED` menjadi `SUPERSEDED` atau `ARCHIVED` | `hermes:feedback`, `data_quality:manage`, `knowledge:archive` | PROPOSED |

## Status `lifecycle_status`

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> IN_REVIEW: submit
    IN_REVIEW --> DRAFT: perubahan diminta
    IN_REVIEW --> PUBLISHED: approval disetujui
    PUBLISHED --> SUPERSEDED: diganti versi baru
    PUBLISHED --> ARCHIVED: diarsipkan
    DRAFT --> ARCHIVED: dibatalkan
    SUPERSEDED --> [*]
    ARCHIVED --> [*]
```

| Status | Arti | Masuk pencarian default dan Hermes |
|---|---|---|
| `DRAFT` | Sedang disusun atau diperbaiki | Tidak |
| `IN_REVIEW` | Menunggu keputusan review/approval | Tidak |
| `PUBLISHED` | Disetujui dan berlaku | Ya, sesuai otorisasi |
| `SUPERSEDED` | Digantikan knowledge lain | Tidak (tetap dapat dibuka untuk jejak) |
| `ARCHIVED` | Tidak lagi dipakai | Tidak |

- **PROPOSED**: Hanya `PUBLISHED` yang masuk pencarian default dan retrieval Hermes (BR-04 di [business-rules](business-rules.md)).
- **PROPOSED**: Perpindahan ke `PUBLISHED` hanya terjadi melalui `approval_requests` bertipe `KNOWLEDGE_PUBLICATION` yang berstatus `APPROVED` (lihat [review-and-approval](../12-governance/review-and-approval.md)).
- **PROPOSED**: Setiap perubahan status dicatat di `audit_logs` (`CREATE`, `UPDATE`, `UPDATE_SECTIONS`, `SUBMIT`, `APPROVE`, `REJECT`, `NEW_VERSION`, `SUPERSEDE`, `ARCHIVE`).
- **PROPOSED**: Pembaruan memakai `revision`; pembaruan dengan revision lama ditolak 409 `REVISION_CONFLICT`.
- **PROPOSED (DEC-20261228-01)**: `PUBLISHED` menjadi `SUPERSEDED` hanya ketika versi barunya terbit (`POST /knowledge/{id}/new-version`, lalu dua persetujuan). `PUBLISHED` atau `DRAFT` menjadi `ARCHIVED` lewat `POST /knowledge/{id}/archive` dengan alasan. Keduanya tidak dapat dibatalkan.

## Pelaku per Tahap

Semua penetapan pelaku di bawah adalah PROPOSED dan berbasis role pengembangan, bukan jabatan.

| Tahap | Role pengembangan yang dapat bertindak |
|---|---|
| Tangkap | Menurut jawaban knowledge owner: knowledge_owner (PIC), team_lead (ketua tim), knowledge_coordinator (tingkat PMP). Pada matriks saat ini `staff` juga dapat (belum sesuai jawaban, PD-1) |
| Validasi | reviewer, team_lead, knowledge_coordinator (tidak boleh pengaju sendiri). Reviewer per tim menurut jawaban: ketua tim dan PIC |
| Organisasikan | knowledge_owner, team_lead, knowledge_coordinator. `staff` saat ini juga memiliki `knowledge:update` (belum sesuai jawaban, PD-1) |
| Temukan / Gunakan | Semua role dengan `search:query` / `hermes:query` sesuai lingkup dan klasifikasi |
| Pelajari | Pengguna Hermes (feedback), knowledge_coordinator (kualitas data, arsip), team_lead (arsip di timnya), knowledge_owner (versi baru) |

- **CONFIRMED (mentor, DEC-20261223-01)**: Publikasi memerlukan persetujuan ketua tim pemilik, lalu Kasi MP atau Kasubdit PMP.
- **CONFIRMED (knowledge owner, deck v1_ slide 24)**: Knowledge owner dan reviewer per tim adalah ketua tim dan PIC yang ditunjuk (OQ-09). **OPEN QUESTION**: penunjukan orangnya dan pemetaan ke role sistem (OQ-25).
- **CONFIRMED (knowledge owner, deck v1_ slide 24)**: Yang dapat mengubah data atau mengunggah adalah ketua tim, kasubdit PMP, Kasi MP, dan PIC yang ditunjuk (OQ-05). Tahap Tangkap, Organisasikan, dan pengajuan review pada tabel di atas hanya dilakukan oleh pihak-pihak ini (BR-33). **Belum sesuai** pada kode: `staff` masih dapat membuat, mengubah, dan mengajukan knowledge (FR-50, PD-1); belum diterapkan.
- **PROPOSED**: Bila pengaju adalah ketua tim atau PIC, reviewer tim adalah orang lain di antara keduanya; approver tidak pernah sama dengan pengaju (BR-06). Aturan untuk tim yang hanya memiliki satu penunjuk adalah OPEN QUESTION (OQ-12).
- **CONFIRMED**: Slide 6 (enam tahap siklus) dan slide 12 tidak berubah pada deck `v1_`; yang berubah hanya pelaku.
- **OPEN QUESTION (OQ-13)**: Retensi knowledge yang `SUPERSEDED` atau `ARCHIVED`.

## Jenis Knowledge

`REGULATION`, `POLICY`, `STUDY`, `SOP`, `PLAYBOOK`, `REPORT`, `MEETING_MATERIAL`, `CLOSE_OUT_NOTE`, `LESSON_LEARNED`, `TACIT_KNOWLEDGE`, `DECISION_RECORD`, `ARCHIVE`, `REFERENCE`, `OTHER` (PROPOSED).

- **NEEDS MENTOR VALIDATION**: Tacit Knowledge SME, Close Out Note, dan Playbook Proses Bisnis disebut deck sebagai arah MP-DSUN (sumber: Proposal v2.4, slide 7).
- **PROPOSED**: Repository Regulasi dan Decision & Meeting Record adalah pengembangan SUNOVATE (sumber: Proposal v2.4, slide 7).

## Acceptance Criteria

- Knowledge `DRAFT`, `IN_REVIEW`, `SUPERSEDED`, `ARCHIVED` tidak muncul pada `GET /search` default dan tidak diambil Hermes.
- Pengaju tidak dapat memutuskan approval atas pengajuannya sendiri.
- Setiap transisi status menghasilkan entri audit.

## Related Documents

- [document-lifecycle](document-lifecycle.md)
- [business-rules](business-rules.md)
- [knowledge-governance](../12-governance/knowledge-governance.md)
- [review-and-approval](../12-governance/review-and-approval.md)
- [retrieval-strategy](../05-ai-rag/retrieval-strategy.md)
