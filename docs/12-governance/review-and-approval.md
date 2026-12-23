# Review dan Approval

**Status:** PROPOSED
**Last Updated:** 2026-12-23

## Purpose

Dokumen ini menjelaskan mekanisme `approval_requests` di SUNOVATE: tipe, status, alur publikasi knowledge, alur aksi tulis Hermes, pemisahan tugas, kedaluwarsa, dan audit. Alur dua persetujuan publikasi ditetapkan mentor (DEC-20261223-01, menjawab OQ-12).

## Confirmed Information

- **CONFIRMED**: SUNOVATE tidak memberikan akses dokumen tanpa otorisasi dan tidak mengambil keputusan keuangan (sumber: brief sesi 2026-10-01).
- **CONFIRMED**: Hermes tidak mengakses database secara langsung (sumber: brief sesi 2026-10-01; ADR-004).

## Tipe Approval

| Tipe | Kegunaan | Status |
|---|---|---|
| `KNOWLEDGE_PUBLICATION` | Satu-satunya jalur knowledge menjadi `PUBLISHED` | PROPOSED |
| `HERMES_WRITE_ACTION` | Permintaan aksi tulis yang terdeteksi dari percakapan Hermes; tidak pernah dieksekusi otomatis | PROPOSED |
| `DOCUMENT_VERSION` | Persetujuan versi dokumen bila diperlukan | PROPOSED; cakupan wajibnya OPEN QUESTION |
| `ACCESS_EXCEPTION` | Pengecualian akses di luar lingkup normal | PROPOSED; kebijakannya OPEN QUESTION (OQ-14) |

## Status Approval

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: diputuskan setuju
    PENDING --> REJECTED: diputuskan tolak
    PENDING --> CANCELLED: dibatalkan pengaju
    PENDING --> EXPIRED: melewati batas waktu
    APPROVED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
```

- **PROPOSED**: Hanya `PENDING` yang dapat diputuskan. Status akhir tidak dapat diubah; pengajuan ulang membuat record baru.

## Alur Publikasi Knowledge

```mermaid
sequenceDiagram
    actor O as Pengaju
    participant API as SUNOVATE API
    participant AR as approval_requests
    actor L as Ketua tim pemilik
    actor R as Kasi MP atau Kasubdit PMP
    participant AL as audit_logs
    O->>API: POST /knowledge/{id}/submit
    API->>AR: buat KNOWLEDGE_PUBLICATION (PENDING)
    API->>AL: SUBMIT
    L->>API: POST /approvals/{id}/decision (APPROVE)
    API->>API: cek knowledge:endorse di tim pemilik, bukan pengaju
    API->>AR: catat persetujuan ketua tim, tetap PENDING
    API->>AL: APPROVE (tahap TEAM_LEAD)
    R->>API: POST /approvals/{id}/decision
    API->>API: cek knowledge:publish, ketua tim sudah setuju, orang berbeda, bukan pengaju
    alt disetujui
        API->>AR: APPROVED
        API->>API: knowledge menjadi PUBLISHED
        API->>AL: APPROVE
    else ditolak
        API->>AR: REJECTED
        API->>API: knowledge kembali DRAFT
        API->>AL: REJECT
    end
```

- **PROPOSED (diimplementasikan di scaffold)**: `POST /knowledge/{id}/submit` memindahkan knowledge DRAFT ke `IN_REVIEW` dan sekaligus membuat approval `KNOWLEDGE_PUBLICATION` berstatus PENDING. REJECT pada tahap mana pun mengembalikannya ke `DRAFT`.
- **CONFIRMED (mentor, DEC-20261223-01)**: Publikasi memerlukan dua persetujuan. Ketua tim pemilik wajib lebih dulu (`knowledge:endorse`), lalu Kasi MP atau Kasubdit PMP (`knowledge:publish`). Knowledge baru menjadi `PUBLISHED` setelah yang kedua. Reviewer hanya dapat REJECT.
- **CONFIRMED (mentor, 2026-12-23)**: Ketua tim yang mengajukan bahan timnya sendiri dianggap sudah memberi persetujuan pertama.
- **PROPOSED**: Keputusan memerlukan `approval:decide` serta lingkup tim dan klasifikasi yang mencakup record terkait.
- **PROPOSED**: Penolakan sebaiknya disertai alasan agar pemilik dapat memperbaiki.

## Alur Aksi Tulis Hermes

```mermaid
sequenceDiagram
    actor U as Pengguna
    participant HG as HermesGateway
    participant AR as approval_requests
    actor R as Pemutus
    U->>HG: POST /hermes/query (permintaan mengubah data)
    HG->>HG: ScopeGuard mendeteksi write intent
    HG->>AR: buat HERMES_WRITE_ACTION (PENDING)
    HG-->>U: REQUIRES_HUMAN_APPROVAL
    R->>AR: keputusan melalui POST /approvals/{id}/decision
```

- **PROPOSED**: Hermes tidak pernah mengeksekusi aksi tulis, termasuk setelah approval disetujui. Persetujuan hanya mencatat keputusan; eksekusi aksi oleh manusia melalui fitur aplikasi yang sesuai.
- **OPEN QUESTION**: Apakah approval `HERMES_WRITE_ACTION` yang disetujui kelak boleh memicu eksekusi otomatis. Sampai diputuskan, jawabannya tidak.
- Detail: [human-approval](../05-ai-rag/human-approval.md).

## Pemisahan Tugas

- **PROPOSED**: Pemutus tidak boleh sama dengan pengaju. API menolak keputusan atas pengajuan sendiri, termasuk bagi role dengan `scope:all_teams`.
- **PROPOSED**: Role dengan `approval:decide`: `knowledge_coordinator`, `team_lead`, `reviewer`. Persetujuan pertama publikasi hanya dari `team_lead` tim pemilik, persetujuan kedua hanya dari `knowledge_coordinator`, dan keduanya harus orang yang berbeda.
- **PROPOSED**: `auditor` dan `system_admin` tidak memutuskan approval.

## Pelaku Menurut Jawaban Knowledge Owner

- **CONFIRMED (knowledge owner, deck v1_ slide 24)**: Knowledge owner dan reviewer pada setiap tim adalah ketua tim dan PIC yang ditunjuk (OQ-09). Yang dapat mengubah data atau mengunggah adalah ketua tim, kasubdit PMP, Kasi MP, dan PIC yang ditunjuk (OQ-05). Pengakuan mentor tertunda (OQ-24).
- **PROPOSED**: Pengaju permintaan `KNOWLEDGE_PUBLICATION` adalah salah satu dari keempat sebutan tersebut (BR-33). Pada kode saat ini `staff` juga dapat mengajukan karena memiliki `knowledge:submit` dan `approval:request`; belum sesuai jawaban (PD-1).
- **PROPOSED**: Reviewer tim adalah ketua tim atau PIC yang bukan pengaju. Keputusan menyetujui publikasi tetap mengikuti separation of duties (BR-06).
- **CONFIRMED (mentor, DEC-20261223-01)**: Publikasi diputuskan ketua tim pemilik, lalu Kasi MP atau Kasubdit PMP. `reviewer` hanya dapat menolak (uji `test_reviewer_can_reject_but_not_approve_publication`).
- **OPEN QUESTION (OQ-25)**: Kasubdit PMP dan Kasi MP memberi persetujuan kedua dan dipetakan ke `knowledge_coordinator` (lintas tim, PROPOSED). Yang belum dijawab: hak menyusun draf bagi staf dan penunjukan PIC.
- **PROPOSED**: Penunjukan ketua tim dan PIC per tim perlu dicatat agar antrean review dan pemeriksaan "bukan pengaju" dapat dikaitkan ke tim yang benar; belum ada entitas penunjukan (FR-51).

| Peristiwa | Pelaku menurut jawaban | Keadaan kode |
|---|---|---|
| Menyusun dan mengajukan knowledge | Ketua tim, PIC, kasubdit PMP, Kasi MP | Ada, tetapi `staff` juga lolos (belum sesuai) |
| Meninjau | Ketua tim dan PIC tim pemilik | Permission `knowledge:review` dan `approval:decide` ada pada `team_lead` dan `reviewer`; `knowledge_owner` tidak memilikinya |
| Memutuskan publikasi | Ketua tim, lalu Kasi MP atau Kasubdit PMP (DEC-20261223-01) | `team_lead` tim pemilik, lalu `knowledge_coordinator` |
| Aksi tulis dari Hermes | Tidak berubah: wajib persetujuan manusia | Berjalan |

Catatan: `knowledge_owner` (representasi PIC) tidak memiliki `approval:decide` atau `knowledge:review` pada matriks saat ini, sehingga PIC belum dapat bertindak sebagai reviewer menurut jawaban OQ-09. Ini celah antara jawaban dan matriks yang perlu diputuskan bersama OQ-25; tidak ada perubahan matriks di dokumen ini.

## Kedaluwarsa

- **PROPOSED**: Approval `PENDING` yang melewati batas waktu menjadi `EXPIRED` dan tidak dapat diputuskan.
- **OPEN QUESTION**: Durasi batas waktu per tipe dan mekanisme pemicunya (saat dibaca atau terjadwal). Scaffold belum memiliki penjadwal; Redis dan message broker tidak dipakai.
- **PROPOSED**: Knowledge yang approval-nya `EXPIRED` tetap `IN_REVIEW` sampai diajukan ulang atau dikembalikan ke `DRAFT`.

## Audit

| Peristiwa | Aksi audit |
|---|---|
| Pengajuan review | `SUBMIT` |
| Keputusan setuju | `APPROVE` |
| Keputusan tolak | `REJECT` |
| Keputusan oleh pihak tanpa izin atau atas pengajuan sendiri | `ACCESS_DENIED` |
| Query Hermes yang menghasilkan approval | `AI_QUERY` |

- **PROPOSED**: Audit bersifat append-only (ADR-010).

## Acceptance Criteria

- `POST /approvals/{id}/decision` oleh pengaju ditolak.
- Knowledge tidak dapat menjadi `PUBLISHED` tanpa approval `APPROVED` yang memuat dua persetujuan dari dua orang berbeda.
- Persetujuan kedua sebelum ketua tim menyetujui ditolak dengan 409.
- Permintaan tulis via Hermes menghasilkan `REQUIRES_HUMAN_APPROVAL` dan tidak mengubah data bisnis.

## Related Documents

- [knowledge-lifecycle](../02-business/knowledge-lifecycle.md)
- [business-rules](../02-business/business-rules.md)
- [human-approval](../05-ai-rag/human-approval.md)
- [permission-matrix](../06-security/permission-matrix.md)
- [audit-logging](../06-security/audit-logging.md)
