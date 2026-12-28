# Endpoint Catalog

**Status:** PROPOSED
**Last Updated:** 2026-12-28

## Purpose
Daftar seluruh endpoint `/api/v1` yang diimplementasikan (scaffold, data dari backend `DATA_BACKEND`: `simulated` default atau `postgres`; kontrak identik pada keduanya, ADR-015). Sumber: `apps/api/sunovate_api/modules/`. OpenAPI hidup: `http://localhost:8000/docs`.

- **PROPOSED (ADR-015)** Pada mode `postgres`, database yang tidak terjangkau menghasilkan 503 `DATABASE_UNAVAILABLE` pada endpoint data, sedangkan timeout, deadlock, atau serialization failure menghasilkan 503 `DATABASE_BUSY` dengan header `Retry-After`; `/health` tetap 200. Urutan key objek JSON bukan bagian kontrak.

"Auth" = cukup login. Endpoint yang mengembalikan satu record mengembalikan 404 bila record di luar scope.

| Method | Path | Permission | Keterangan |
|---|---|---|---|
| GET | `/health` | publik | status, versi, environment, `dataBackend` |
| GET | `/health/database` | publik | uji koneksi PostgreSQL; 503 bila tidak tersedia |
| POST | `/auth/dev/login` | publik (dev) | body `{email}`; token pengembangan |
| GET | `/auth/me` | Auth | principal: role, permission, tim, clearance |
| GET | `/users` | `user:read` | paginasi |
| GET | `/teams` | `team:read` | tujuh tim |
| GET | `/roles` | `role:read` | role + permission |
| GET | `/permissions` | `role:read` | katalog permission |
| GET | `/classifications` | Auth | empat tingkat |
| GET | `/knowledge` | `knowledge:read` | filter `q`, `status`, `type`, `teamCode`; paginasi; tanpa `status`, bahan yang digantikan atau diarsipkan tidak ikut |
| POST | `/knowledge/chunk-preview` | `knowledge:review` | membagi teks contoh secara deterministik; hanya preview di memori, tidak menyimpan atau menerbitkan |
| POST | `/knowledge/extract-preview` | `knowledge:review` | membaca TXT/MD/PDF/DOCX/XLSX/XLS simulasi secara terbatas di memori; indikasi instruksi AI menghasilkan `QUARANTINED`; berkas sumber tidak disimpan |
| POST | `/knowledge/chunk-drafts` | `knowledge:review` + `knowledge:create` + `document:create` + `document:version` | menyimpan hasil review sebagai knowledge DRAFT; indikasi instruksi AI dikarantina sebelum persistence; judul wajib diawali `SIMULASI -`; tidak masuk SAVI |
| GET | `/knowledge/drafts/search` | Auth + `knowledge:read`; role `knowledge_owner` atau `knowledge:review` | FTS PostgreSQL atau fallback leksikal atas draf terotorisasi; pemilik hanya draf miliknya, pemeriksa sesuai scope tim dan klasifikasi; audit tidak menyimpan kata kunci |
| GET | `/knowledge/{id}` | `knowledge:read` | detail + dokumen + bagian teks |
| POST | `/knowledge` | `knowledge:create` | draf baru untuk tim dalam scope; `sections` opsional untuk isi per bagian (perlu `document:create`), teks berisi perintah untuk AI ditolak 422; `tags` duplikat dibuang (kemunculan pertama dipertahankan) |
| PATCH | `/knowledge/{id}` | `knowledge:update`; draf orang lain memerlukan `document:version` | hanya DRAFT; wajib `revision`; `null` berarti field tidak diubah; `tags` didedupe seperti POST |
| POST | `/knowledge/{id}/submit` | `knowledge:submit` + `approval:request`; draf orang lain memerlukan `document:version` | DRAFT ke IN_REVIEW, membuat approval `KNOWLEDGE_PUBLICATION` |
| POST | `/knowledge/{id}/download-policy` | `approval:decide` + `knowledge:endorse` di tim pemilik atau `knowledge:publish` | `{revision, downloadAllowed}`; juga untuk bahan terbit; audit `SET_DOWNLOAD_POLICY` |
| POST | `/knowledge/{id}/new-version` | `knowledge:create` + `document:create` + `document:version` | hanya dari PUBLISHED; menyalin isi ke draf baru; 409 bila versi baru lain sedang disusun; audit `NEW_VERSION` |
| PUT | `/knowledge/{id}/sections` | `knowledge:update` + `document:create`; draf orang lain memerlukan `document:version` | `{revision, sections: [{sectionLabel, content}]}`; hanya DRAFT; tiap simpanan menjadi versi dokumen baru; teks berisi perintah untuk AI ditolak 422; audit `UPDATE_SECTIONS` |
| POST | `/knowledge/{id}/archive` | `knowledge:update`; draf: penulisnya, ketua tim, atau `knowledge:archive`; bahan terbit: hanya ketua tim pemilik (`knowledge:endorse`) | `{revision, reason}`; DRAFT langsung diarsipkan; PUBLISHED membuat permintaan `KNOWLEDGE_ARCHIVE` (`meta.approvalRequestId`) dan tetap terbit sampai disetujui; 409 bila sudah diajukan; audit `ARCHIVE` atau `REQUEST_ARCHIVE` |
| GET | `/approvals` | `approval:request` atau `approval:decide` | permintaan milik pengaju atau dalam cakupan pemeriksa; filter `status`, `requestType`, `teamCode`; hasil knowledge yang terbaca diperkaya dengan judul bahan, status bahan, dan nama pengaju |
| POST | `/approvals/{id}/decision` | `approval:decide`; keputusan arsip memerlukan `knowledge:archive`; APPROVE publikasi memerlukan `knowledge:endorse` di tim pemilik, lalu `knowledge:publish` | keputusan manusia dengan alasan; persetujuan ketua tim membiarkan status PENDING dan mengubah `stage` menjadi `KNOWLEDGE_MANAGEMENT`; 409 bila belum giliran; pengaju tidak boleh memutuskan permintaannya sendiri |
| GET | `/documents` | `document:read` | referensi yang terbaca |
| GET | `/documents/{id}` | `document:read` | detail + status provider |
| GET | `/documents/{id}/versions` | `document:read` | daftar versi |
| POST | `/documents/{id}/versions` | `document:version` | hanya `local://`; checksum duplikat 409 |
| GET | `/search?q=` | `search:query` + `knowledge:read` | FTS PostgreSQL atau fallback leksikal atas knowledge PUBLISHED terbaca |
| GET | `/dashboard/summary` | `work:read` | metrik, perlu perhatian, tugas per status, knowledge terbaru |
| GET | `/work-outputs` | `work:read` | filter `teamCode`; `deadlineState` |
| GET | `/work-outputs/{id}` | `work:read` | + tugas + milestone |
| POST | `/work-outputs` | `work:create` | team scope + clearance; 201 |
| PATCH / DELETE | `/work-outputs/{id}` | `work:update` | revision wajib; delete soft delete |
| GET | `/tasks` | `work:read` | filter `status`, `deadlineState`, `teamCode` |
| POST | `/tasks` | `work:create` | output terkait opsional; harus satu tim |
| PATCH / DELETE | `/tasks/{id}` | `work:update` | wajib `revision`; delete soft delete |
| GET | `/milestones` | `work:read` | |
| POST / PATCH / DELETE | `/milestones[/{id}]` | `work:create` / `work:update` | output terkait wajib dan satu tim |
| GET | `/pending-matters` | `pending:read` | |
| GET | `/follow-ups` | `pending:read` | |
| POST / PATCH / DELETE | `/pending-matters[/{id}]` | `pending:manage` | team scope + clearance |
| POST / PATCH / DELETE | `/follow-ups[/{id}]` | `pending:manage` | induk opsional dan satu tim |
| GET | `/audit-logs` | `audit:read` | filter `action`; terbaru dulu |
| GET | `/approvals` | `approval:request` atau `approval:decide` | milik sendiri + yang boleh diputuskan dalam scope |
| POST | `/approvals/{id}/decision` | `approval:decide` (+ `knowledge:publish` untuk APPROVE publikasi) | body `{decision, revision, reason}` |
| POST | `/hermes/query` | `hermes:query` + `search:query` | body `{question, conversationId?}` |
| POST | `/hermes/messages/{id}/feedback` | `hermes:feedback` | hanya pesan milik sendiri |
| GET | `/hermes/sme-question-intake` | `knowledge:review` + `scope:all_teams` | register mentor/SME read-only; `MENTOR_PROVIDED_DRAFT`; diblokir dari retrieval/jawaban SAVI |
| GET | `/providers` | `provider:read` | status provider; semua non-produksi |
| GET | `/data-quality-issues` | `data_quality:read` | |
| GET | `/exports/work?kind=` | `work:read` (+ `pending:read` untuk `pending`/`followUps`) | berkas `.xlsx` berisi baris yang boleh dibaca; `kind` = `outputs`, `tasks`, `milestones`, `pending`, `followUps`; audit `WORK_EXPORT` |
| GET | `/exports/attention` | `work:read` | berkas `.xlsx` seluruh daftar "Perlu ditindaklanjuti"; audit `WORK_EXPORT` |
| GET | `/exports/knowledge/{id}` | `knowledge:read` | berkas `.docx` pengetahuan terbit; 403 bila ditandai tidak bisa diunduh; audit `KNOWLEDGE_EXPORT` |
| GET | `/secure-documents` | `document:read` | hanya dokumen RAHASIA yang diberikan kepada pemanggil; tanpa isi (ADR-020) |
| GET | `/secure-documents/manageable` | `secure_document:manage_team` atau `secure_document:manage_all` | dokumen yang pembacanya boleh dikelola pemanggil |
| GET | `/secure-documents/{id}` | `document:read` + pembaca terdaftar | metadata; 404 bila tidak diberikan |
| POST | `/secure-documents/{id}/acknowledgements` | `document:read` + pembaca terdaftar | persetujuan pernyataan kerahasiaan, berlaku 30 menit; 201 |
| GET | `/secure-documents/{id}/pages/{n}` | `document:read` + pembaca terdaftar + persetujuan berlaku | satu halaman PNG bertanda air; 428 tanpa persetujuan, 429 bila melebihi 40 halaman per menit |
| GET / POST | `/secure-documents/{id}/readers` | pengelola dokumen (ketua tim pemilik atau Kasubdit PMP) | daftar pembaca; beri akses `{email}` dengan validasi clearance |
| DELETE | `/secure-documents/{id}/readers/{email}` | pengelola dokumen | cabut akses dan tutup penampil yang terbuka |

## Contoh: `GET /knowledge?pageSize=2`

```json
{
  "data": [
    {
      "id": "<uuid>",
      "title": "SIMULASI - SOP Registrasi Metadata Dokumen Knowledge",
      "knowledgeType": "SOP",
      "lifecycleStatus": "PUBLISHED",
      "sharingScope": "DIRECTORATE",
      "classificationCode": "INTERNAL",
      "ownerTeamCode": "PSUN",
      "revision": 1,
      "dataOrigin": "SIMULATED_DATA"
    }
  ],
  "meta": { "dataLabel": "SIMULATED_DATA", "page": 1, "pageSize": 2, "total": 4, "totalPages": 2 }
}
```

## Contoh: `POST /hermes/query`

Request: `{ "question": "Apa saja metadata wajib saat mendaftarkan dokumen knowledge?" }`

```json
{
  "data": {
    "conversationId": "<uuid>",
    "messageId": "<uuid>",
    "decision": "ANSWERED",
    "reason": "ok",
    "answer": "Berdasarkan sumber yang dapat Anda akses:\n\n1. Setiap dokumen ... [1]\n\n...",
    "citations": [
      { "index": 1, "knowledgeEntryId": "<uuid>", "documentChunkId": "<uuid>",
        "title": "SIMULASI - SOP Registrasi Metadata Dokumen Knowledge",
        "sectionLabel": "Langkah 1", "versionLabel": "v1.0", "knowledgeType": "SOP",
        "classificationCode": "INTERNAL" }
    ],
    "excludedPassages": 0,
    "approvalRequestId": null
  },
  "meta": { "dataLabel": "SIMULATED_DATA", "provider": "development" }
}
```

Nilai `decision` lain: `INSUFFICIENT_EVIDENCE`, `REFUSED_OUT_OF_SCOPE`, `REFUSED_GENERAL_CODING`, `REFUSED_POLICY`, `REQUIRES_HUMAN_APPROVAL` (dengan `approvalRequestId`), `BLOCKED_BY_OUTPUT_GUARD`.

## Belum diimplementasikan (PROPOSED)

CRUD pengguna/tim/role, approval khusus monitoring kerja, upload/ekstraksi dokumen produksi, notifikasi di luar aplikasi, eksekusi aksi Hermes setelah approval, template resmi naskah dinas. Endpoint ekstraksi simulasi bukan upload produksi dan tidak menyimpan file.

Draft Workspace FR-56 juga belum diimplementasikan. Kontrak kandidat mencakup `/work-attachments`, versi draft, submit, return, publish, revisions, withdraw, dan `/access-grants`. Endpoint tersebut tidak boleh ditambahkan ke OpenAPI aktif sebelum OQ-35 disetujui. Spesifikasi lengkap: [work-file-draft-workspace.md](../02-business/work-file-draft-workspace.md).

## Related Documents
- [permission-matrix.md](../06-security/permission-matrix.md)
- [error-format.md](error-format.md)
- [openapi-guidelines.md](openapi-guidelines.md)
