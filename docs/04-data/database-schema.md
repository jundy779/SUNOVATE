# Database Schema

**Status:** PROPOSED
**Last Updated:** 2026-10-06

## Purpose
Katalog fisik 31 tabel pada revisi Alembic `0001_initial_schema`, `0002_ordering_columns`, dan `0003_secure_document_readers` (head) (sumber: `apps/api/sunovate_api/db/models.py`, `apps/api/alembic/versions/`).

## Revisi
| Revisi | Isi |
|---|---|
| `0001_initial_schema` | 30 tabel, ekstensi, trigger, indeks (tidak diubah setelah diterapkan) |
| `0003_secure_document_readers` | Tabel `secure_document_readers` untuk daftar pembaca dokumen RAHASIA (ADR-020, DEC-20261021-02) |
| `0002_ordering_columns` | **PROPOSED (ADR-015)** `audit_logs.seq` (`BIGINT GENERATED ALWAYS AS IDENTITY`, `uq_audit_logs_seq`) untuk urutan insert audit; `knowledge_tags.position` (`INTEGER NOT NULL DEFAULT 0`, `ck_knowledge_tags_position`: `position >= 0`) untuk urutan tag. Downgrade menghapus kedua kolom. Trigger append-only tidak diubah |

## Mode Persistence Runtime

Diperiksa ulang 2026-10-06: `apps/api/sunovate_api/db/models.py` mendefinisikan 30 tabel, `0001_initial_schema` membuat 30 tabel, dan `0002_ordering_columns` hanya menambah `audit_logs.seq` dan `knowledge_tags.position`. Tidak ada tabel atau kolom yang ditambahkan oleh pembaruan dokumentasi ini.

| Mode | Pengaturan | Persistensi | Pemakaian |
|---|---|---|---|
| `simulated` | `DATA_BACKEND=simulated` (default) | Store in-memory dari dataset `SIMULATED_DATA` (`store/dataset.py`); data yang dibuat lewat API hilang saat API restart (KL-01) | Pengembangan lokal dan `pnpm test` |
| `postgres` | `DATA_BACKEND=postgres` dengan `DATABASE_URL`, setelah `pnpm db:migrate` dan `pnpm db:seed` | Data dan audit tersimpan di PostgreSQL dan tercakup backup database (ADR-015, PROPOSED) | `pnpm db:test`, smoke manual, dan kandidat pilot |

- **CONFIRMED (implementasi)**: `APP_ENV=production` menolak `DATA_BACKEND=simulated` dan dev auth aktif (`core/config.py`).
- **PROPOSED (rekomendasi)**: Pilot pada komputer khusus sebagai server (jawaban knowledge owner, OQ-07, DEC-20261002-05) memakai `DATA_BACKEND=postgres`, karena store simulasi tidak persisten. Rekomendasi ini belum diuji pada server nyata (KL-02) dan server belum ada (OQ-23).
- **PROPOSED**: Seed hanya menambah baris (`ON CONFLICT DO NOTHING`); perubahan katalog permission tidak menghapus baris lama pada database yang sudah berjalan (lihat [logical-data-model.md](logical-data-model.md)).
- **Belum ada di skema**: representasi penunjukan ketua tim dan PIC per tim (usulan di [logical-data-model.md](logical-data-model.md)) serta entitas yield dan kepemilikan SBN (OUT OF SCOPE, ADR-013; OQ-21).

## Ekstensi dan objek khusus
- `CREATE EXTENSION vector` (pgvector).
- Fungsi `audit_logs_reject_mutation()` dan trigger `audit_logs_append_only` (BEFORE UPDATE OR DELETE).
- Kolom `search_vector` (`tsvector` GENERATED STORED, konfigurasi `simple`) pada `knowledge_entries` (title + summary) dan `document_chunks` (content), masing-masing dengan indeks GIN.
- Penamaan constraint konsisten (`pk_`, `fk_`, `uq_`, `ck_`, `ix_`).

## Tabel
`G` = memiliki kolom governance (lihat [logical-data-model.md](logical-data-model.md)).

| # | Tabel | Kolom khusus | G |
|---|---|---|---|
| 1 | `data_classifications` | `code` (unik), `rank` (unik), `label`, `description` | |
| 2 | `teams` | `code` (unik), `name`, `description`, `validation_status`, `status` | |
| 3 | `users` | `email` (unik), `display_name`, `clearance_code` FK, `status` | |
| 4 | `team_memberships` | `user_id`, `team_id` | |
| 5 | `roles` | `code` (unik), `name`, `description` | |
| 6 | `permissions` | `code` (unik), `description` | |
| 7 | `role_permissions` | `role_id`, `permission_id` | |
| 8 | `user_roles` | `user_id`, `role_id`, `team_id` (nullable) | |
| 9 | `knowledge_entries` | `title`, `knowledge_type`, `summary`, `lifecycle_status`, `sharing_scope`, `version_label`, `effective_date`, `expires_at`, `next_review_date` (migrasi `0006`, DEC-20261208-01), `metadata_only` (migrasi `0007`, DEC-20261221-01), `download_allowed` (migrasi `0010`, DEC-20261223-02), `source_note`, `superseded_by_id`, `replaces_id`, `archived_at`, `archived_by`, `archive_reason` (migrasi `0011`, DEC-20261228-01), `published_at`, `search_vector` | G |
| 10 | `document_references` | `knowledge_entry_id`, `title`, `provider`, `provider_location`, `external_id`, `mime_type`, `current_version_id`, `status` | G |
| 11 | `document_versions` | `document_reference_id`, `version_label`, `checksum_sha256`, `size_bytes`, `provider_location`, `extraction_status`, `failure_reason`, `created_by` | |
| 12 | `document_chunks` | `document_version_id`, `knowledge_entry_id`, `chunk_index`, `section_label`, `content`, `search_vector` | |
| 13 | `embedding_references` | `document_chunk_id`, `model_name`, `dimensions`, `embedding vector` | |
| 14 | `tags` | `slug` (unik), `label` | |
| 15 | `knowledge_tags` | `knowledge_entry_id`, `tag_id`, `position` (0002; urutan tag, 0-based) | |
| 16 | `regulation_relations` | `source_entry_id`, `target_entry_id`, `relation_type`, `scope_text` (migrasi `0008`, DEC-20261221-02), `note`, `created_by`; indeks unik (sumber, tujuan, tipe, `coalesce(scope_text, '')`) | |
| 17 | `work_outputs` | `title`, `description`, `status`, `priority`, `progress`, `start_date`, `target_date` | G |
| 18 | `tasks` | `work_output_id`, `title`, `description`, `status`, `priority`, `progress`, `start_date`, `due_date`, `assignee_user_id` | G |
| 19 | `milestones` | `work_output_id`, `title`, `status`, `due_date` | G |
| 20 | `pending_matters` | `title`, `description`, `status`, `due_date` | G |
| 21 | `follow_ups` | `pending_matter_id`, `title`, `status`, `due_date` | G |
| 22 | `ai_conversations` | `user_id`, `title`, `channel` | |
| 23 | `ai_messages` | `conversation_id`, `role`, `content`, `decision`, `classification_code`, `prompt_version` | |
| 24 | `ai_citations` | `message_id`, `citation_index`, `knowledge_entry_id`, `document_chunk_id`, `score` | |
| 25 | `ai_feedback` | `message_id`, `user_id`, `rating`, `comment` | |
| 26 | `audit_logs` | `occurred_at`, `actor_user_id`, `action`, `entity_type`, `entity_id`, `outcome`, `request_id`, `detail jsonb`, `data_origin`, `seq` (0002; identity, urutan insert, tidak muncul di respons API) (tanpa `created_at`/`updated_at`) | |
| 27 | `approval_requests` | `request_type`, `target_entity_type`, `target_entity_id`, `status`, `requested_by`, `lead_approved_by`, `lead_approved_at`, `lead_approval_reason`, `decided_by`, `decided_at`, `decision_reason`, `expires_at`, `payload jsonb` | G |
| 28 | `notifications` | `recipient_user_id`, `notification_type`, `title`, `body`, `entity_type`, `entity_id`, `channel`, `dedupe_key` (unik), `read_at`, `classification_code` | |
| 29 | `integration_sync_logs` | `provider_kind`, `provider_name`, `operation`, `status`, `started_at`, `finished_at`, `records_processed`, `error_summary`, `is_production` | |
| 30 | `data_quality_issues` | `entity_type`, `entity_id`, `issue_type`, `severity`, `description`, `status` | G |
| 31 | `secure_document_readers` | `document_id` (tanpa FK; dokumen di vault), `user_id` FK, `granted_by` FK nullable; unik `document_id` + `user_id` (0003) | |

Tidak ada kolom yang menyimpan isi file biner.

## Validasi yang dijalankan (2026-10-01)
`pnpm db:check` pada PostgreSQL sementara + pgvector 0.6.2: upgrade head, `alembic check` (tidak ada drift model vs migrasi), seed (run kedua menyisipkan 0 baris), 30 tabel (31 tabel sejak `0003_secure_document_readers`, diperiksa ulang 2026-10-21), FTS `metadata` menemukan 2 chunk, `data_origin` non-simulasi = 0, UPDATE pada `audit_logs` ditolak, downgrade base berhasil.

## Validasi yang dijalankan (2026-10-02)
`pnpm db:check` setelah revisi `0002_ordering_columns`: upgrade `0001` lalu `0002`, `alembic check` tanpa drift, seed run kedua 0 baris, `knowledge_tags` terisi `position`, `audit_logs.seq` terisi, trigger append-only tetap menolak UPDATE, downgrade `0002` -> `0001` -> base berhasil. Hasil aktual di `CHANGELOG.md`.

## Related Documents
- [migration-guide.md](../11-operations/migration-guide.md)
- [metadata-schema.md](metadata-schema.md)
