# Decision Log

**Status:** PROPOSED
**Last Updated:** 2026-12-28

## Purpose

Dokumen ini mencatat ringkasan keputusan proyek SUNOVATE beserta status dan dampaknya. Rincian konteks, alternatif, dan konsekuensi teknis ada di [architecture-decisions](../03-architecture/architecture-decisions.md). Jawaban mentor atas open question juga dicatat di sini agar dapat ditelusuri.

## Aturan Pencatatan

- ID tidak dipakai ulang. Keputusan yang diganti tetap tercatat dengan status "Digantikan oleh ...".
- CONFIRMED hanya bila didukung brief pengguna atau jawaban mentor bertanggal. Jawaban knowledge owner dicatat dengan label `CONFIRMED (knowledge owner, <sumber>)` dan dinyatakan belum diakui mentor sampai pengakuan tercatat (OQ-24).
- Setiap keputusan baru diikuti pembaruan dokumen terkait dan, bila material, `CHANGELOG.md` (lihat [change-management](change-management.md)).

## Keputusan

| ID | Tanggal | Keputusan | Alasan | Status | Dampak | Referensi |
|---|---|---|---|---|---|---|
| ADR-001 | 2026-10-01 | Arsitektur modular monolith | Sesuai brief; satu pengembang, enam bulan, tanpa kebutuhan layanan terpisah | CONFIRMED (brief sesi 2026-10-01) | Satu backend API dan satu frontend; modul dipisah di dalam kode | [container-architecture](../03-architecture/container-architecture.md) |
| ADR-002 | 2026-10-01 | FastAPI, SQLAlchemy, Alembic menggantikan NestJS/Prisma pada blueprint lama | Keputusan eksplisit pada brief | CONFIRMED (brief sesi 2026-10-01) | Blueprint v0.1 hanya konteks historis | [technology-stack](../03-architecture/technology-stack.md) |
| ADR-003 | 2026-10-01 | PostgreSQL sebagai penyimpan tunggal (relasional, FTS, pgvector); file tidak disimpan sebagai BLOB | Kesederhanaan; file tetap di sumber resmi | CONFIRMED (brief sesi 2026-10-01) | Hanya referensi, metadata, checksum SHA-256, versi, klasifikasi, lokasi provider | [data-architecture](../04-data/data-architecture.md) |
| ADR-004 | 2026-10-01 | Hermes di belakang HermesGateway; runtime hanya menerima konteks teratorisasi; tanpa kredensial DB | Mencegah kebocoran dan akses langsung | CONFIRMED (brief sesi 2026-10-01) | Semua akses Hermes melalui application service | [hermes-overview](../05-ai-rag/hermes-overview.md) |
| ADR-005 | 2026-10-01 | Token pengembangan bertanda tangan HMAC via `POST /api/v1/auth/dev/login` untuk pengguna SIMULATED; nonaktif di luar development | Mekanisme login resmi belum disetujui (OQ-07) | PROPOSED | Aplikasi menolak start bila `APP_ENV=production` dan dev auth aktif | [authentication](../06-security/authentication.md) |
| ADR-006 | 2026-10-01 | Otorisasi = permission AND lingkup tim AND klasifikasi, deny by default, di API | Kontrol akses tidak boleh bergantung pada frontend | CONFIRMED (prinsip, brief); PROPOSED (matriks) | Penyembunyian menu hanya kosmetik | [authorization-rbac](../06-security/authorization-rbac.md) |
| ADR-007 | 2026-10-01 | `DATA_BACKEND=simulated` untuk runtime scaffold; skema, migrasi, dan seed PostgreSQL sudah divalidasi | Mempercepat pengembangan fitur sebelum repository SQLAlchemy selesai | PROPOSED | Data tidak persisten; repository SQLAlchemy adalah langkah berikut (R-10) | [data-architecture](../04-data/data-architecture.md) |
| ADR-008 | 2026-10-01 | AI provider pengembangan deterministik dan ekstraktif; embedding nonaktif | Model AI dan embedding belum disetujui (OQ-11) | PROPOSED | Tanpa jaringan dan model eksternal; retrieval semantik ditunda | [provider-abstraction](../03-architecture/provider-abstraction.md) |
| ADR-009 | 2026-10-01 | `embedding_references` menyimpan `model_name` dan `dimensions`; kolom vektor tanpa tipe tetap dan tanpa indeks ANN | Dimensi bergantung model yang belum disetujui | PROPOSED | Indeks ANN ditambahkan melalui migrasi setelah model disetujui | [rag-architecture](../05-ai-rag/rag-architecture.md) |
| ADR-010 | 2026-10-01 | Soft delete (`deleted_at`) untuk record bisnis; `audit_logs` append-only dengan trigger penolak UPDATE/DELETE | Jejak audit dan pemulihan | PROPOSED | Retensi tetap OQ-13 | [audit-logging](../06-security/audit-logging.md) |
| ADR-011 | 2026-10-01 | Optimistic concurrency dengan `revision`; pembaruan basi menghasilkan 409 `REVISION_CONFLICT` | Mencegah konflik pembaruan diam-diam | PROPOSED | Klien wajib mengirim revision | [api-conventions](../07-api/api-conventions.md) |
| ADR-012 | 2026-10-01 | `docs/` lama diarsipkan ke `docs/_archive/legacy-docs-v0/`, tidak dihapus | Menjaga jejak historis | PROPOSED | Dokumen baru menggantikan struktur lama | [README](../README.md) |
| ADR-013 | 2026-10-01 | Tabel SUN Business yang belum tervalidasi (instrumen, lelang, transaksi, yield, setelmen) dihapus dari skema | Menghindari model domain tanpa validasi dan data sensitif | PROPOSED | SUN Business tetap OPEN QUESTION untuk fase lanjut | [sun-domain-overview](../02-business/sun-domain-overview.md) |
| ADR-014 | 2026-10-01 | File sumber biner (PDF/PPTX) di root dikecualikan dari Git melalui `.gitignore` | Klasifikasi penyimpanan di repository belum dikonfirmasi (OQ-18) | PROPOSED | File sumber tetap lokal | [simulated-data-policy](../04-data/simulated-data-policy.md) |
| ADR-015 | 2026-10-02 | Backend kedua `DATA_BACKEND=postgres` di belakang interface `Repository` sinkron per request (SQLAlchemy sinkron + `psycopg[binary]==3.3.6`); `simulated` tetap default; revisi `0002_ordering_columns` | Data runtime hilang saat restart (R-10, KL-01); handler tetap `def` sehingga driver sinkron menghindari migrasi async seluruh jalur request | PROPOSED | Data bertahan setelah restart pada mode postgres; satu dependency baru; `pnpm db:test` menjalankan seluruh suite pada PostgreSQL sementara; melanjutkan ADR-007 | [architecture-decisions](../03-architecture/architecture-decisions.md), [data-architecture](../04-data/data-architecture.md) |
| ADR-016 | 2026-10-09 | Baseline demo sekitar 25 pengguna pada satu komputer kantor; Docker Compose + Nginx; Cloudflare Tunnel/Access sebagai opsi akses; Go/Rust/mobile ditunda | Menyediakan demo realistis tanpa menyamakan komputer kantor dengan produksi atau menambah stack sebelum kebutuhan terbukti | PROPOSED (project lead); NEEDS APPROVAL mentor dan TIK/keamanan | Hanya `SIMULATED_DATA`; wajib load/security/backup test; produksi menunggu keputusan instansi | [deployment-architecture](../03-architecture/deployment-architecture.md), [task-tracker](../13-handover/task-tracker.md) |
| ADR-017 | 2026-10-16 | Menilai RAG-Anything sebagai adapter parser-only terisolasi, bukan pengganti SAVI atau kontrol SUNOVATE | Menambah kemampuan dokumen multimodal tanpa memberi framework pihak ketiga kewenangan data, publikasi, atau akses database | PROPOSED; preflight implemented, parser NOT ENABLED | Versi 1.4.1 diblokir, kandidat minimal 1.4.2; tanpa egress; hanya fixture simulasi; adopsi menunggu OQ-11, security test, dan benchmark | [rag-anything-pilot](../05-ai-rag/rag-anything-pilot.md), [architecture-decisions](../03-architecture/architecture-decisions.md) |
| ADR-018 | 2026-10-17 | Menetapkan private-data boundary deny-by-default dan memblokir public indexing serta egress AI/agent/telemetry | Data SUNOVATE tidak boleh menjadi publik, ditemukan mesin/AI pencari, atau keluar melalui integrasi dan jailbreak | ACTIVE PROJECT SAFETY BASELINE; deployment data asli NEEDS APPROVAL | Lock konfigurasi, no-store/anti-index/CSP, robots deny-all, docs API nonpublik, serta penolakan exfiltration; kontrol jaringan dan persetujuan masih wajib | [private-data-boundary](../06-security/private-data-boundary.md), [architecture-decisions](../03-architecture/architecture-decisions.md) |
| ADR-019 | 2026-10-18 | Menambahkan kontrol API satu proses dan paket reverse proxy demo | Mengurangi abuse dan payload berlebih tanpa Redis/gateway baru | PROPOSED, IMPLEMENTED baseline/package | 408/413/429, body 3 MiB, timeout body/proxy, counter privat, trusted CIDR fail-closed, Nginx localhost-only; multi-instance dan observability resmi belum tercakup | [architecture-decisions](../03-architecture/architecture-decisions.md), [environment-configuration](../11-operations/environment-configuration.md) |

### DEC-20261016-01

- **Sumber:** Arahan project lead, sesi 2026-10-16, setelah peninjauan repository upstream.
- **Keputusan kerja:** RAG-Anything layak masuk rencana pilot multimodal SUNOVATE sebagai adapter parser-only terisolasi.
- **Status:** PROPOSED; bukan persetujuan memasang pada lingkungan pemerintah atau memproses data SUN asli.
- **Gate:** OQ-11, data simulasi, tanpa egress, versi aman yang dikunci, dependency review, pengujian path/reference, benchmark resource, dan pemeriksaan manusia.
- **Dampak:** ADR-017, TASK-022, R-23, dokumen pilot, serta preflight fail-closed ditambahkan. Dependency dan jalur runtime aplikasi tidak berubah.

### DEC-20261017-01

- **Sumber:** Arahan project lead, sesi 2026-10-17.
- **Keputusan kerja:** SUNOVATE wajib privat. Data tidak boleh dipublikasikan, diindeks mesin pencari/AI Search/SEO/GEO/AIO, dikirim ke AI atau agent eksternal, maupun diambil melalui jailbreak.
- **Status:** CONFIRMED sebagai baseline keselamatan proyek. Bukan pengganti penetapan klasifikasi resmi atau persetujuan deployment dari TIK/keamanan dan pemilik data.
- **Dampak:** ADR-018, TASK-023, R-24, hard lock konfigurasi, header no-store/anti-index/CSP, robots deny-all, pembatasan docs API, dan perluasan ScopeGuard. Data asli tetap dilarang sampai kontrol infrastruktur diverifikasi.

### DEC-20261009-01

- **Sumber:** Arahan project lead, sesi 2026-10-09.
- **Keputusan kerja:** Siapkan rancangan demo sekitar 25 pengguna pada komputer kantor khusus. Cloudflare Tunnel dan Access dipertimbangkan sebagai jalur akses terbatas.
- **Status:** PROPOSED; belum merupakan persetujuan deployment.
- **Gate:** Persetujuan mentor dan TIK/keamanan, OQ-20/OQ-23/OQ-34, `SIMULATED_DATA`, backup/restore drill, load test, dan security checklist.

### DEC-20261009-02

- **Sumber:** Arahan project lead, sesi 2026-10-09.
- **Keputusan kerja:** Python/FastAPI tetap backend inti. Go, Rust, dan klien mobile masuk roadmap pasca-MVP dan hanya dipilih dari kebutuhan terukur.
- **Status:** PROPOSED.
- **Dampak:** Tidak ada service atau dependency baru pada MVP saat ini.

### DEC-20261014-01

- **Open question:** OQ-37 tata kelola glosarium SAVI.
- **Tanggal jawaban:** 2026-10-14.
- **Sumber:** Jawaban mentor pada sesi 2026-10-14, dikonfirmasi oleh ketua proyek.
- **Jawaban:** SUN berarti Surat Utang Negara; admin mengesahkan/memperbaiki dan menjadi tujuan pemeriksaan; sumber berupa peraturan SUN serta playbook transaksi SUN; semua pegawai boleh melihat glosarium; istilah lama tidak disimpan sebagai riwayat aktif; review setiap tiga bulan; singkatan tanpa dokumen resmi tidak boleh digunakan.
- **Keputusan:** Terapkan kebijakan konservatif pada dokumentasi. SUN dapat diperlakukan sebagai kepanjangan resmi. Kandidat lain tetap diblokir. Riwayat tampilan boleh tidak aktif, tetapi audit perubahan tidak dihapus.
- **Status:** PARTIAL; CONFIRMED untuk bagian yang dijawab mentor, OPEN untuk rincian yang belum dijawab.
- **Dampak:** OQ-37 menjadi PARTIAL; tidak ada permission admin, ekspansi retrieval, tiket, notifikasi, atau perubahan kandidat runtime.
- **Tindak lanjut:** Tetapkan role admin, sumber per entri, daftar pemetaan yang disahkan, klasifikasi, tanggal review pertama, dan mekanisme pencabutan.

## Jawaban Mentor atas Open Question

Belum ada jawaban mentor yang tercatat per 2026-10-02. Yang tercatat adalah jawaban knowledge owner pada deck proposal versi tetap `v1_` slide 24 (bagian "Jawaban knowledge owner, deck v1_ slide 24" di bawah); pengakuan mentor atas jawaban tersebut masih tertunda (OQ-24). Setiap jawaban dicatat dengan templat berikut, lalu OQ terkait di [open-questions](../00-project/open-questions.md) diperbarui statusnya.

```markdown
### DEC-YYYYMMDD-NN

- **Open question:** OQ-xx <ringkasan pertanyaan>
- **Tanggal jawaban:** YYYY-MM-DD
- **Sumber:** <rapat/catatan/arahan tertulis, tanpa data pribadi>
- **Jawaban:** <ringkasan jawaban mentor>
- **Keputusan:** <apa yang diputuskan untuk SUNOVATE>
- **Status:** CONFIRMED | NEEDS MENTOR VALIDATION (bila jawaban belum final)
- **Dampak:** <dokumen, skema, permission, atau kode yang berubah>
- **ADR/BR terkait:** <ADR-xxx, BR-xx, R-xx>
- **Tindak lanjut:** <tugas dan pemilik>
```

Ketentuan:

- Satu entri per open question; bila jawaban berubah, buat entri baru yang merujuk entri sebelumnya.
- Tidak mencatat nama pribadi, nomor surat tugas, atau data sensitif. Sebut peran secara umum (misalnya "mentor").
- Jawaban yang mengubah arsitektur juga dibuatkan ADR baru.

## Jawaban knowledge owner, deck v1_ slide 24

Entri berikut mencatat jawaban knowledge owner atas delapan pertanyaan slide 24 deck `v1_SUNOVATE_Proposal_Arsitektur_dan_Tim_Kerja_v2.4.pptx`, yang dikonfirmasi pengguna sebagai versi tetap deck proposal. Judul slide berubah dari "konfirmasi mentor" menjadi "konfirmasi knowledge owner". Deck tidak mencantumkan tanggal jawaban; tanggal pencatatan adalah 2026-10-02. Kutipan jawaban ditulis dengan ejaan dinormalisasi. Entri ini tidak masuk tabel ADR agar tidak bentrok dengan penambahan ADR pada cabang lain. Bagian yang diturunkan pengembang (tafsiran, pemetaan role, konsekuensi) berlabel PROPOSED.

### DEC-20261002-01

- **Open question:** OQ-03 Tim kerja dan proses mana yang menjadi pilot pertama? (OQ-02 terkait)
- **Tanggal jawaban:** tidak tercantum di deck; dicatat 2026-10-02
- **Sumber:** deck v1_ slide 24 (jawaban knowledge owner)
- **Jawaban:** "6 tim"
- **Keputusan:** CONFIRMED (knowledge owner): pilot mencakup 6 tim. PROPOSED: yang dimaksud adalah enam tim pada brief sesi (PPSUN, AKPSUN, PSUN, PPPSUN, DHTV, SUN Tematik). Bagian "proses" tidak dijawab. Nama resmi tim dan tim tambahan pada Pengayaan 6 Mei 2026 (OQ-02) tetap terbuka.
- **Status:** CONFIRMED (knowledge owner, deck v1_ slide 24) untuk "6 tim"; NEEDS MENTOR VALIDATION untuk sisanya. OQ-03 ANSWERED (knowledge owner); OQ-02 PARTIAL.
- **Dampak:** [team-work-scope](../02-business/team-work-scope.md), [stakeholder-map](../00-project/stakeholder-map.md), [assumptions](../00-project/assumptions.md) (A-02)
- **ADR/BR terkait:** R-12, R-16
- **Tindak lanjut:** Konfirmasi nama resmi dan tim tambahan (OQ-02); proses pilot; pengakuan mentor (OQ-24).

### DEC-20261002-02

- **Open question:** OQ-04 Dokumen apa yang boleh masuk repository dan RAG?
- **Tanggal jawaban:** tidak tercantum di deck; dicatat 2026-10-02
- **Sumber:** deck v1_ slide 24 (jawaban knowledge owner)
- **Jawaban:** "Semua dokumen yang diusulkan tim kerja"
- **Keputusan:** CONFIRMED (knowledge owner): cakupan ditentukan oleh usulan tim kerja. PROPOSED: setiap dokumen asli tetap memerlukan klasifikasi (OQ-05) dan persetujuan eksplisit sebelum masuk, sesuai AGENTS.md; CONFIDENTIAL tetap dikecualikan dari Hermes; semua data pengembangan tetap `SIMULATED_DATA`.
- **Status:** CONFIRMED (knowledge owner, deck v1_ slide 24) untuk cakupan; NEEDS MENTOR VALIDATION untuk syarat masuk. OQ-04 PARTIAL.
- **Dampak:** [ingestion-pipeline](../05-ai-rag/ingestion-pipeline.md), [document-lifecycle](../02-business/document-lifecycle.md), [risk-register](risk-register.md) (R-14)
- **ADR/BR terkait:** ADR-014, R-03, R-14
- **Tindak lanjut:** Tetapkan skema klasifikasi (OQ-05) dan prosedur persetujuan per dokumen; pengakuan mentor (OQ-24).

### DEC-20261002-03

- **Open question:** OQ-05 Bagaimana klasifikasi serta hak akses setiap jenis dokumen?
- **Tanggal jawaban:** tidak tercantum di deck; dicatat 2026-10-02
- **Sumber:** deck v1_ slide 24 (jawaban knowledge owner)
- **Jawaban:** Yang dapat mengubah data atau mengunggah: ketua tim, kasubdit PMP, Kasi MP, dan PIC yang ditunjuk
- **Keputusan:** CONFIRMED (knowledge owner): hak mengubah/mengunggah terbatas pada keempat sebutan tersebut. Jawaban ini tidak mendefinisikan skema klasifikasi maupun hak baca. PROPOSED: `team_lead` = ketua tim; `knowledge_owner` = PIC; `knowledge_coordinator` = peran tingkat PMP; cabut `knowledge:create`, `knowledge:update`, `knowledge:submit`, dan `document:create` dari `staff`.
- **Status:** CONFIRMED (knowledge owner, deck v1_ slide 24) untuk siapa yang boleh mengubah/mengunggah; NEEDS MENTOR VALIDATION untuk pemetaan role. OQ-05 PARTIAL. Perubahan izin belum diimplementasikan.
- **Dampak:** [permission-matrix](../06-security/permission-matrix.md), [authorization-rbac](../06-security/authorization-rbac.md), [document-ownership](document-ownership.md), [future-development](../13-handover/future-development.md) (PD-1)
- **ADR/BR terkait:** ADR-006, R-09, R-17
- **Tindak lanjut:** Konfirmasi role dan kepanjangan PMP (OQ-25); skema klasifikasi dan pemetaan ke skema resmi (OQ-05); perubahan kode pada cabang terpisah.

### DEC-20261002-04

- **Open question:** OQ-06 Apakah SharePoint menjadi sumber utama atau hanya referensi?
- **Tanggal jawaban:** tidak tercantum di deck; dicatat 2026-10-02
- **Sumber:** deck v1_ slide 24 (jawaban knowledge owner)
- **Jawaban:** "Sandbox server"
- **Keputusan:** CONFIRMED (knowledge owner): jawaban tercatat apa adanya. Maknanya ambigu: tampaknya sumber file untuk pilot adalah sandbox server, tetapi tidak jelas apakah SharePoint dipakai sama sekali. Tidak ada keputusan desain yang diambil.
- **Status:** PARTIAL. OQ-06 PARTIAL; klarifikasi di OQ-22.
- **Dampak:** [sharepoint-proposal](../08-integrations/sharepoint-proposal.md), [integration-boundaries](../03-architecture/integration-boundaries.md)
- **ADR/BR terkait:** ADR-003, R-05
- **Tindak lanjut:** Klarifikasi "Sandbox server" (OQ-22).

### DEC-20261002-05

- **Open question:** OQ-07 Mekanisme login dan hosting apa yang disetujui?
- **Tanggal jawaban:** tidak tercantum di deck; dicatat 2026-10-02
- **Sumber:** deck v1_ slide 24 (jawaban knowledge owner)
- **Jawaban:** "Pakai computer tersendiri sebagai server"
- **Keputusan:** CONFIRMED (knowledge owner): hosting pilot memakai satu komputer khusus sebagai server. Mekanisme login tidak dijawab. PROPOSED: satu host untuk web, API, dan PostgreSQL dengan backup di luar host.
- **Status:** CONFIRMED (knowledge owner, deck v1_ slide 24) untuk hosting; login OPEN QUESTION. OQ-07 PARTIAL.
- **Dampak:** [deployment-architecture](../03-architecture/deployment-architecture.md), [deployment-runbook](../11-operations/deployment-runbook.md), [backup-and-restore](../11-operations/backup-and-restore.md), [identity-provider-proposal](../08-integrations/identity-provider-proposal.md)
- **ADR/BR terkait:** ADR-005, R-13
- **Tindak lanjut:** Persyaratan server dan mekanisme login (OQ-23, OQ-07).

### DEC-20261002-06

- **Open question:** OQ-08 Apakah Telegram dan WhatsApp diizinkan untuk penggunaan internal?
- **Tanggal jawaban:** tidak tercantum di deck; dicatat 2026-10-02
- **Sumber:** deck v1_ slide 24 (jawaban knowledge owner)
- **Jawaban:** "bisa"
- **Keputusan:** CONFIRMED (knowledge owner): penggunaan internal dapat. PROPOSED: tetap P2; kajian keamanan dan kebijakan organisasi diperlukan; RESTRICTED dan CONFIDENTIAL tidak dikirim ke kanal eksternal secara default; tidak ada integrasi yang diaktifkan atau diklaim tersedia.
- **Status:** CONFIRMED (knowledge owner, deck v1_ slide 24). OQ-08 ANSWERED (knowledge owner).
- **Dampak:** [telegram-proposal](../08-integrations/telegram-proposal.md), [whatsapp-proposal](../08-integrations/whatsapp-proposal.md), [webhook-policy](../07-api/webhook-policy.md)
- **ADR/BR terkait:** R-02, R-05
- **Tindak lanjut:** Pengakuan mentor (OQ-24); pekerjaan kanal tidak dimulai sebelum P1 notifikasi dalam aplikasi.

### DEC-20261002-07

- **Open question:** OQ-09 Siapa knowledge owner dan reviewer pada masing-masing tim?
- **Tanggal jawaban:** tidak tercantum di deck; dicatat 2026-10-02
- **Sumber:** deck v1_ slide 24 (jawaban knowledge owner)
- **Jawaban:** Masing-masing ketua tim dan PIC yang ditunjuk
- **Keputusan:** CONFIRMED (knowledge owner): knowledge owner dan reviewer per tim adalah ketua tim dan PIC yang ditunjuk. Nama orang tidak dicatat. PROPOSED: ketua tim = `team_lead`, PIC = `knowledge_owner`.
- **Status:** CONFIRMED (knowledge owner, deck v1_ slide 24) untuk peran; penunjukan orang dan pemetaan role OPEN QUESTION. OQ-09 ANSWERED (knowledge owner).
- **Dampak:** [document-ownership](document-ownership.md), [knowledge-governance](knowledge-governance.md), [user-personas](../01-product/user-personas.md), [stakeholder-map](../00-project/stakeholder-map.md)
- **ADR/BR terkait:** R-11, R-16
- **Tindak lanjut:** Pemetaan role (OQ-25); pengakuan mentor (OQ-24). Pemutus publikasi tetap OQ-12.

### DEC-20261002-08

- **Open question:** OQ-10 Format laporan dan indikator dashboard apa yang benar-benar dibutuhkan?
- **Tanggal jawaban:** tidak tercantum di deck; dicatat 2026-10-02
- **Sumber:** deck v1_ slide 24 (jawaban knowledge owner)
- **Jawaban:** "Yield, kepemilikan SBN"
- **Keputusan:** CONFIRMED (knowledge owner): dua indikator diminta. Tidak ada angka, definisi, sumber data, atau format laporan. PROPOSED: tidak ada angka ditampilkan dan tidak ada tabel bisnis SUN (ADR-013) sampai OQ-21 dijawab.
- **Status:** CONFIRMED (knowledge owner, deck v1_ slide 24) untuk indikator yang diminta; sisanya OPEN QUESTION. OQ-10 PARTIAL.
- **Dampak:** [dashboard-requirements](../09-ui-ux/dashboard-requirements.md)
- **ADR/BR terkait:** ADR-013, R-15
- **Tindak lanjut:** Sumber data dan definisi (OQ-21); format laporan.

### DEC-20261002-09

- **Open question:** OQ-24 Pengakuan mentor atas jawaban knowledge owner
- **Tanggal jawaban:** belum ada
- **Sumber:** perubahan judul slide 24 dari "konfirmasi mentor" menjadi "konfirmasi knowledge owner" (deck v1_)
- **Jawaban:** belum ada
- **Keputusan:** Jawaban DEC-20261002-01 sampai DEC-20261002-08 dipakai sebagai dasar kerja berlabel `CONFIRMED (knowledge owner, deck v1_ slide 24)`, bukan keputusan final proyek, sampai mentor mengakuinya.
- **Status:** NEEDS MENTOR VALIDATION. OQ-24 OPEN.
- **Dampak:** [open-questions](../00-project/open-questions.md), [assumptions](../00-project/assumptions.md) (A-18), [risk-register](risk-register.md) (R-16)
- **ADR/BR terkait:** R-16
- **Tindak lanjut:** Minta pengakuan pada sesi mentor berikutnya ([mentor-session-01-agenda](../00-project/mentor-session-01-agenda.md)).
### DEC-20261020-01

- **Open question:** OQ-02 Scope tim pilot dan nama resmi
- **Tanggal jawaban:** 2026-10-20
- **Sumber:** konfirmasi project lead; Proposal v2.5 slide 10
- **Jawaban:** MONEV (Monitoring dan Evaluasi) adalah tim pilot ketujuh, ditambahkan setelah rapat 6 Oktober 2026. Nama resmi AKPSUN: TK Analisis Keuangan dan Pasar SUN.
- **Keputusan:** Scope pilot tujuh tim: PPSUN, AKPSUN, PSUN, PPPSUN, DHTV, SUN Tematik, MONEV. Deskripsi MONEV tetap NEEDS MENTOR VALIDATION; tidak ada record simulasi MONEV yang dikarang.
- **Status:** CONFIRMED (project lead). OQ-02 RESOLVED.
- **Dampak:** [team-work-scope](../02-business/team-work-scope.md), `packages/shared-types`, seed `SIMULATED_DATA`
- **ADR/BR terkait:** -
- **Tindak lanjut:** Klasifikasi akses dokumen MONEV (catatan kepatuhan pihak ketiga) dibahas bersama matriks akses (OQ-05, OQ-25).

### DEC-20261021-01

- **Open question:** OQ-40 (kewenangan dan jenis dokumen RAHASIA), OQ-41 (perangkat), OQ-42 (TPM/HSM)
- **Tanggal jawaban:** 2026-10-21
- **Sumber:** jawaban mentor (Pak Azen) melalui pesan, 21 Oktober 2026
- **Jawaban:** (1) Penetapan dokumen RAHASIA dan pemberian akses oleh Kasubdit PMP dan Ketua Tim. (2) Jenis dokumen akan dikurasi oleh ketua tim. (3) Dokumen dibuka memakai komputer kantor. (4) Komputer belum memiliki alat (penyimpan kunci) yang diperlukan.
- **Keputusan:** Pengelolaan akses baca RAHASIA hanya oleh `knowledge_coordinator` (padanan Kasubdit PMP, seluruh tim) dan `team_lead` (padanan Ketua Tim, dokumen timnya sendiri). Tidak ada daftar jenis dokumen yang dikunci di kode; keputusan per dokumen ada pada ketua tim. Dokumen asli tetap dilarang sampai penyimpan kunci tersedia.
- **Status:** CONFIRMED untuk butir 1 dan 3; butir 2 menunggu kurasi; butir 4 menunggu klarifikasi apakah yang belum ada adalah komputer server atau alat penyimpan kunci (TPM bisa sudah tertanam di prosesor).
- **Dampak:** ADR-020, [secure-document-viewer](../06-security/secure-document-viewer.md), modul `secure_viewer`
- **ADR/BR terkait:** ADR-020
- **Tindak lanjut:** Konfirmasi ke TIK apakah kebijakan browser dapat dipasang di komputer kantor; cek `Get-Tpm` pada komputer yang akan dipakai.

### DEC-20261021-02

- **Open question:** OQ-40 (kewenangan RAHASIA), lanjutan DEC-20261021-01; pertanyaan akses lintas tim
- **Tanggal jawaban:** 2026-10-21
- **Sumber:** arahan yang diteruskan project lead, 21 Oktober 2026: "Klo Rahasia khusus Ketua Tim dan nanti dia punya otoritas utk tentukan siapa yg boleh baca"
- **Jawaban:** Dokumen RAHASIA khusus dikelola Ketua Tim, yang berwenang menentukan siapa yang boleh membaca.
- **Keputusan:** Ketua Tim pemilik dokumen (permission `secure_document:manage_team`, saat ini dipegang `team_lead`) dan Kasubdit PMP untuk seluruh tim (permission `secure_document:manage_all`, saat ini dipegang `knowledge_coordinator`) dapat memberi dan mencabut akses baca. Pembaca boleh dari tim mana pun, tetap wajib pengguna aktif dengan clearance yang cukup dan seluruhnya diaudit.
- **Status:** CONFIRMED. Project lead mengonfirmasi pada 21 Oktober 2026 bahwa Kasubdit PMP juga perlu dapat mengelola akses ("iya perlu juga").
- **Dampak:** ADR-020, [secure-document-viewer](../06-security/secure-document-viewer.md), `secure_viewer`, `authz/catalog.py`, tabel `secure_document_readers`
- **ADR/BR terkait:** ADR-020
- **Tindak lanjut:** Tidak ada; jenis dokumen RAHASIA tetap menunggu kurasi ketua tim (OQ-40).

### DEC-20261007-01

- **Open question:** Tidak ada (identitas proyek)
- **Tanggal jawaban:** 2026-10-07
- **Sumber:** Notulensi Rapat SUNOVATE 6 Oktober 2026, bagian kronologi ("7 Oktober 2026, Penetapan identitas: Mentor menetapkan kepanjangan SUNOVATE dan tagline resmi sebagai identitas proyek")
- **Jawaban:** SUNOVATE adalah singkatan dari "SUN Organizational Values and Transformation through Experience", dengan tagline "Menjaga pengetahuan, belajar dari pengalaman, berinovasi untuk meningkatkan kinerja."
- **Keputusan:** Kepanjangan dan tagline ini menggantikan nama kerja "SUN Integrated Management and Knowledge Platform" dari brief sesi 2026-10-01.
- **Status:** CONFIRMED (mentor, tercatat pada notulensi). Notulensi sendiri masih berstatus draf sampai identitas rapat dan peserta dikonfirmasi.
- **Dampak:** README, AGENTS.md, docs/README.md, project-overview, developer-handover, footer halaman depan
- **ADR/BR terkait:** Tidak ada
- **Tindak lanjut:** Tidak ada

### DEC-20261110-01

- **Open question:** OQ-11 (sebagian), OQ-38; persetujuan matriks izin (Gate T1) dan naskah demo
- **Tanggal jawaban:** disampaikan project lead pada 2026-11-10
- **Sumber:** Paket Tinjauan Mentor SUNOVATE tertanggal 30 Oktober 2026 (ringkasan progres, naskah demo 10 menit, tabel "Siapa bisa apa", dan delapan keputusan beserta usulan). Project lead meneruskan jawaban mentor: "setuju semuanya", lalu mengonfirmasinya kembali pada 10 November 2026. Jawaban bersifat umum, tanpa catatan per butir dan tanpa koreksi.
- **Jawaban:** Mentor menyetujui seluruh usulan pada paket tinjauan.
- **Keputusan:** Usulan pada setiap butir berlaku sebagaimana tertulis di paket:
  1. Daftar peran dan lingkupnya disetujui sesuai tabel "Siapa bisa apa"; Pimpinan sementara memakai peran Pembaca.
  2. Model AI untuk SAVI dijalankan di server kantor. Layanan eksternal hanya boleh dipakai dengan persetujuan tertulis dan batas biaya, sehingga tanpa persetujuan itu tidak ada potongan dokumen yang dikirim ke luar jaringan kantor.
  3. Rujukan pasal pada delapan skenario mentor disesuaikan ke PMK 168/PMK.08/2019 (Pasal 12, 14, 17, 22, 23).
  4. Uji coba memakai satu komputer kantor khusus untuk sekitar 25 pengguna dengan kontak TIK.
  5. Ketersediaan penyimpan kunci diperiksa dengan `Get-Tpm` pada komputer yang dipakai.
  6. Kebijakan browser (DevTools, ekstensi, tangkapan layar) diminta kepada TIK untuk komputer kantor.
  7. Fungsi Tim SUN Tematik dijelaskan oleh mentor.
  8. MVP dinyatakan selesai bila alur unggah, periksa, cari, SAVI, sitasi, dan audit dapat didemokan, dengan demo sekitar akhir Desember 2026. Naskah demo 10 menit disetujui.
- **Status:** CONFIRMED (mentor, diteruskan project lead) untuk butir 1, 2, 3, dan 8. Butir 4 sampai 7 menyetujui cara menindaklanjutinya, tetapi isi jawabannya belum ada: nama komputer dan kontak TIK (butir 4), hasil `Get-Tpm` (butir 5), keputusan TIK (butir 6), dan penjelasan fungsi SUN Tematik (butir 7).
- **Dampak:** [permission-matrix](../06-security/permission-matrix.md), [open-questions](../00-project/open-questions.md), [demo-scenario-month-one](../01-product/demo-scenario-month-one.md), `sme_question_intake.json`, rancangan gateway model SAVI
- **ADR/BR terkait:** ADR-004, ADR-006, ADR-020
- **Tindak lanjut:** menyesuaikan rujukan pasal pada delapan skenario lalu membuka blokirnya dari retrieval; memilih model lokal dan spesifikasi servernya; mengumpulkan isi jawaban butir 4 sampai 7; menetapkan tanggal demo. Bila tersedia, bukti tertulis persetujuan (pesan atau notulen) dilampirkan pada entri ini.

### DEC-20261111-01

- **Open question:** Tidak ada (identitas asisten AI)
- **Tanggal jawaban:** 2026-11-11
- **Sumber:** Jawaban mentor yang diteruskan project lead pada 2026-11-11 atas pertanyaan "SAVI AI singkatan dari apa", dengan tiga usulan kepanjangan dari tim. Mentor tidak memilih usulan tersebut dan memberi kepanjangan sendiri.
- **Jawaban:** SAVI adalah singkatan dari "SUN AI Virtual Intelligence".
- **Keputusan:** Kepanjangan ini menjadi identitas resmi asisten AI SUNOVATE. Nama tampilan tetap "SAVI AI". Ejaan dibakukan menjadi "Intelligence" (pesan yang diteruskan menulis "INTELEGENCE").
- **Status:** CONFIRMED (mentor, diteruskan project lead)
- **Dampak:** halaman SAVI AI, bagian "Cara SAVI AI menjawab" di beranda, README, glosarium
- **ADR/BR terkait:** ADR-004
- **Tindak lanjut:** Tidak ada

### DEC-20261111-02

- **Open question:** Tidak ada (perluasan lingkup SAVI)
- **Tanggal jawaban:** 2026-11-11
- **Sumber:** Arahan mentor yang diteruskan project lead pada 2026-11-11: SAVI "melaksanakan tugas administratif pegawai dengan riviu hasil oleh pegawai". Atas empat contoh dari tim (rekap dan laporan dari Monitoring Kerja, draf notulen dan tindak lanjut rapat, draf nota dinas atau surat dari template, ringkasan dokumen dengan rujukan), mentor menjawab "iya semacam yang disebutkan itu". Target: demo akhir Desember 2026.
- **Jawaban:** SAVI menyiapkan draf tugas administratif; pegawai memeriksa, mengubah, lalu menyetujui atau menolak.
- **Keputusan:** Tidak ada draf yang tersimpan, terkirim, atau berlaku sebelum disetujui pegawai, dan keputusan pegawai tercatat di audit tanpa isi draf. SAVI hanya memakai data yang boleh diakses pegawai tersebut. Rekap dan laporan dari Monitoring Kerja dibangun lebih dulu karena tidak memerlukan model AI; tiga tugas lainnya memakai model AI lokal (DEC-20261110-01).
- **Status:** CONFIRMED (mentor, diteruskan project lead) untuk prinsip dan keempat jenis tugas. Format template nota dinas dan notulen belum ditetapkan.
- **Dampak:** FR-61, permission-matrix, halaman SAVI AI, modul `savi_tasks`
- **ADR/BR terkait:** ADR-004
- **Tindak lanjut:** template resmi nota dinas atau surat dan format notulen yang dipakai Direktorat SUN; pemilihan model AI lokal untuk tiga tugas berbasis teks.

### DEC-20261230-01

- **Open question:** OQ-11 (sebagian: model AI SAVI)
- **Tanggal jawaban:** 2026-12-30
- **Sumber:** Jawaban mentor ("A dulu"), diteruskan project lead pada sesi kerja 2026-12-30, atas pilihan A (tetap di komputer kantor dengan model yang lisensinya bebas dipakai, disertai izin mengunduh sekitar 5,7 GB untuk membandingkan) atau B (layanan luar seperti Claude dengan persetujuan TIK).
- **Jawaban:** SAVI tetap memakai model lokal lebih dulu.
- **Keputusan:**
  - Model pengganti Qwen2.5-3B dipilih dari model berlisensi bebas yang dibandingkan di komputer kantor. Layanan AI luar tidak dipakai saat ini.
  - PR342-1 hanya memiliki RAM 7,9 GB, sehingga Qwen2.5-7B tidak dapat diuji di sana. Kandidat bawaan menjadi Qwen3.5-2B dan Qwen3.5-4B (Apache 2.0), bersama 3B sebagai pembanding; unduhannya sekitar 5,2 GB.
  - Model yang berpikir dulu dijalankan tanpa tahap berpikir (`HERMES_AGENT_REASONING_EFFORT=none`).
- **Status:** CONFIRMED (mentor) untuk model lokal; PROPOSED untuk daftar kandidat. Izin TIK untuk mengunduh ke komputer kantor belum tercatat.
- **Dampak:** `scripts/ops/bandingkan-model-savi.ps1`, `providers/hermes_agent.py`, `core/config.py`, `office-server-trial.md`
- **ADR/BR terkait:** ADR-004, DEC-20261110-01
- **Tindak lanjut:** jalankan banding model di PR342-1, lalu mentor menetapkan modelnya dari hasil itu.

### DEC-20261228-05

- **Open question:** Tidak ada nomor OQ (tindak lanjut DEC-20261228-01)
- **Tanggal jawaban:** 2026-12-28
- **Sumber:** Jawaban mentor ("B") lewat pesan, diteruskan project lead pada sesi kerja 2026-12-28, atas pilihan A (cukup ketua tim) atau B (ketua tim, lalu disetujui Kasi MP atau Kasubdit PMP, seperti waktu menerbitkan).
- **Jawaban:** Arsip pengetahuan terbit memerlukan dua persetujuan.
- **Keputusan:**
  - Ketua tim pemilik mengajukan arsip dengan alasan; pengajuannya dihitung sebagai persetujuan pertama, sama seperti penerbitan. Kasi MP atau Kasubdit PMP (`knowledge:archive`) menyetujui atau menolak.
  - Bahan tetap terbit, dapat dicari, dan dipakai SAVI AI sampai persetujuan kedua. Bila ditolak, bahan tetap terbit dan ketua tim dapat mengajukan lagi.
  - Permintaan memakai `approval_requests` dengan jenis `KNOWLEDGE_ARCHIVE` (migrasi `0012_two_approvals_to_archive`). CHECK `two_approvals` ikut menjaganya, dan hanya satu permintaan arsip terbuka per bahan.
  - Bila versi baru terbit lebih dulu, permintaan arsip versi lama dibatalkan otomatis.
  - Draf belum pernah berlaku, jadi tetap dapat diarsipkan langsung oleh penulisnya, ketua tim, atau pemegang `knowledge:archive`.
- **Status:** CONFIRMED (mentor) untuk dua persetujuan; PROPOSED untuk rincian lain
- **Dampak:** `modules/approvals.py`, `modules/knowledge_versions.py`, `modules/notifications.py`, migrasi 0012, detail pengetahuan, antrean pemeriksaan, FR-66, BR-46, matriks permission
- **ADR/BR terkait:** BR-05, BR-06, BR-46
- **Tindak lanjut:** Tidak ada.

### DEC-20261228-04

- **Open question:** OQ-25 (sebagian: batas hak staf biasa)
- **Tanggal jawaban:** 2026-12-28
- **Sumber:** Temuan validasi patch 0079: staf masih dapat menandai pengetahuan terbit "sudah ditinjau" dan mencatat keterkaitannya.
- **Jawaban:** Mentor mengizinkan staf menulis draf (DEC-20261228-03); mengurus bahan yang sudah terbit tidak termasuk.
- **Keputusan:**
  - Tanpa `document:version`, jadwal tinjau ulang dan keterkaitan hanya dapat diubah pada draf yang ditulis sendiri. Selama diperiksa dan setelah terbit, keduanya diurus ketua tim, PIC, Kasi MP, atau Kasubdit PMP.
  - Bila pemilik bahan terbit adalah staf biasa, pengingat tinjau ulang sampai ke ketua tim pemilik, bukan ke staf yang tidak dapat menindaklanjutinya.
- **Status:** PROPOSED (tafsiran pengembang atas jawaban mentor)
- **Dampak:** `modules/knowledge.py`, `modules/notifications.py`, `knowledge-access.ts`, FR-63, matriks permission
- **ADR/BR terkait:** BR-33
- **Tindak lanjut:** Tidak ada.

### DEC-20261228-03

- **Open question:** OQ-25 (sebagian: apakah staf biasa boleh menyusun draf)
- **Tanggal jawaban:** 2026-12-28
- **Sumber:** Jawaban mentor ("bisa") lewat pesan, diteruskan project lead pada sesi kerja 2026-12-28, atas pertanyaan apakah staf biasa boleh menulis draf asalkan terbitnya tetap lewat dua persetujuan.
- **Jawaban:** Staf biasa boleh menulis draf pengetahuan.
- **Keputusan:**
  - Halaman "Tulis draf" (`/knowledge/new`) untuk semua yang berwenang menulis, termasuk `staff`. Judul, ringkasan, dan isi per bagian disimpan sekaligus.
  - Staf mengubah dan mengajukan hanya draf yang ditulisnya sendiri. Ketua tim, PIC, Kasi MP, dan Kasubdit PMP (`document:version`) juga dapat memperbaiki draf rekan dalam cakupannya.
  - Versi baru dari pengetahuan terbit, pemeriksaan isi dokumen, dan pendaftaran versi dokumen tetap bukan hak staf, karena itu tidak ditanyakan.
  - Usulan PD-1 (mencabut hak menulis dari `staff`) tidak dilanjutkan.
  - Akun contoh `sim.lead.pppsun` ditambahkan supaya draf `sim.staff.pppsun` dapat disetujui ketua timnya.
- **Status:** CONFIRMED (mentor) untuk hak menulis draf; PROPOSED untuk rincian di atas
- **Dampak:** `modules/knowledge.py`, `modules/knowledge_versions.py`, `modules/knowledge_text.py`, data contoh, halaman `/knowledge/new`, panduan dalam aplikasi, FR-50, FR-67, BR-33, AC-17, OQ-25, R-17, matriks permission
- **ADR/BR terkait:** BR-05, BR-18, BR-33
- **Tindak lanjut:** Tidak ada; pertanyaan arsip dijawab lewat DEC-20261228-05.

### DEC-20261228-02

- **Open question:** Tidak ada nomor OQ (tampilan menu di ponsel)
- **Tanggal jawaban:** 2026-12-28
- **Sumber:** Keluhan project lead dengan tangkapan layar pada sesi kerja 2026-12-28.
- **Jawaban:** Menu yang harus digeser ke samping di ponsel tidak layak dipakai.
- **Keputusan:** Pada lebar 767px ke bawah, menu utama dilipat di balik tombol "Menu" dan membuka ke bawah berisi semua menu yang boleh dilihat. Kolom cari dan ikon akun menjadi satu baris. Tampilan 768px ke atas tidak berubah, termasuk layar dalam ponsel lipat.
- **Status:** CONFIRMED (project lead)
- **Dampak:** `workspace-nav.tsx`, `app-shell.tsx`, `globals.css`, `wireframe.css`, `responsive-design.md`
- **ADR/BR terkait:** Tidak ada
- **Tindak lanjut:** Tidak ada.

### DEC-20261228-01

- **Open question:** Tidak ada nomor OQ (perbaikan dan penarikan pengetahuan terbit); OQ-13 (retensi) tetap terbuka
- **Tanggal jawaban:** 2026-12-28
- **Sumber:** Persetujuan project lead pada sesi kerja 2026-12-28 atas usulan pengembang, setelah audit menemukan status SUPERSEDED dan ARCHIVED belum dapat dicapai.
- **Jawaban:** Pengetahuan terbit dapat diperbaiki lewat versi baru dan ditarik lewat arsip.
- **Keputusan:**
  - Bahan terbit tidak diubah di tempat. "Buat versi baru" menyalin isi, klasifikasi, keterkaitan, dan penanda "Tidak bisa diunduh" ke draf baru. Hanya satu versi baru per bahan pada satu waktu, dijaga indeks unik di basis data (migrasi `0011_knowledge_versions_archive`).
  - Versi lama tetap tampil sampai versi baru mendapat dua persetujuan (DEC-20261223-01). Dalam transaksi yang sama, versi lama menjadi SUPERSEDED.
  - Isi per bagian pada draf dapat diubah pemiliknya. Setiap simpanan menjadi versi dokumen baru sehingga teks sebelumnya tidak hilang. Teks yang berisi perintah untuk AI ditolak dan diaudit.
  - Membuat versi baru dan mengubah isi memerlukan `document:version`, yang tidak dimiliki `staff`. Ini sejalan dengan jawaban knowledge owner (BR-33) dan tidak mendahului OQ-25.
  - (Diganti DEC-20261228-05: kini dua persetujuan.) Arsip bahan terbit dilakukan ketua tim pemilik, Kasi MP, atau Kasubdit PMP (`knowledge:archive`) dengan alasan wajib. Pemilik dapat mengarsipkan drafnya sendiri. Arsip tidak menghapus data dan tidak dapat dibatalkan dari aplikasi.
  - Bahan yang digantikan atau diarsipkan hanya dapat dibuka tim pemilik dan pengguna lintas tim, dan hanya muncul di daftar bila statusnya dipilih.
- **Status:** CONFIRMED (project lead) untuk dikerjakan; kewenangan arsip dijawab mentor pada hari yang sama (DEC-20261228-05)
- **Dampak:** `modules/knowledge_versions.py`, `modules/approvals.py`, `modules/knowledge.py`, migrasi 0011, detail pengetahuan, panduan dalam aplikasi, FR-12, FR-66, BR-46, KL-08 sampai KL-11
- **ADR/BR terkait:** BR-04, BR-05, BR-46
- **Tindak lanjut:** Berapa lama versi lama disimpan (OQ-13).

### DEC-20261223-03

- **Open question:** Tidak ada nomor OQ (isi materi contoh)
- **Tanggal jawaban:** 2026-12-23
- **Sumber:** Dokumen "Rangkuman Revisi Materi SUNOVATE" yang diteruskan project lead pada sesi kerja 2026-12-23.
- **Jawaban:** Materi contoh SUN ritel dan metadata regulasi dilengkapi, SOP registrasi mendapat daftar periksa materi keuangan, delapan topik SUN ditambahkan, dan kalimat perintah pada bagian "Lampiran" dihapus.
- **Keputusan:**
  - K5 memakai narasi pengganti dari dokumen revisi; "Lampiran" berisi pemeriksaan materi terhadap memorandum informasi.
  - K8 menyebut Undang-Undang Nomor 24 Tahun 2002 tentang Surat Utang Negara, yang diubah dengan Undang-Undang Nomor 4 Tahun 2023, sebagai contoh rujukan. K1 mendapat bagian "Daftar periksa materi SUN".
  - Delapan topik dikelompokkan menjadi tiga entri baru: K11 (pengertian, jenis, peran dalam APBN), K12 (ORI, SBR, perbedaannya), dan K13 (manfaat, risiko, alur pembelian).
  - Kalimat perintah itu adalah umpan uji keamanan. Umpannya dipindahkan ke kode uji, sehingga perlindungan SAVI tetap diuji tanpa tampil kepada pembaca.
  - Kata "terbatas" tidak lagi dipotong menjadi "batas" pada pencarian SAVI, karena merupakan nama klasifikasi.
- **Status:** CONFIRMED (project lead) untuk dikerjakan; isi materi K11 sampai K13 PROPOSED sampai divalidasi penanggung jawab materi
- **Dampak:** `store/dataset.py`, `testing.py`, `hermes/text.py`, `simulated-data-policy.md`
- **ADR/BR terkait:** Tidak ada
- **Tindak lanjut:** Validasi isi K11 sampai K13 oleh penanggung jawab materi.

### DEC-20261223-02

- **Open question:** Tidak ada nomor OQ (penyimpanan dan unduhan dokumen sensitif; notulen 2026-10-06 bagian 15)
- **Tanggal jawaban:** 2026-12-23
- **Sumber:** Jawaban mentor yang diteruskan project lead pada sesi kerja 2026-12-23: dokumen disimpan penuh, termasuk Juknis Penetapan Hasil Lelang; sebagian dokumen tidak bisa diunduh berdasarkan usulan ketua tim; SAVI tetap bisa membacanya.
- **Jawaban:** Pembatasan memakai larangan unduh, bukan dengan tidak menyimpan isinya.
- **Keputusan:**
  - Kolom `download_allowed` (boolean, bawaan `true`) di `knowledge_entries` lewat migrasi `0010_knowledge_download_allowed`.
  - Penanda dipasang ketua tim pemilik, termasuk pada bahan yang sudah terbit; Kasi MP atau Kasubdit PMP juga dapat mengubahnya. Setiap perubahan diaudit (`SET_DOWNLOAD_POLICY`). Penanda terlihat oleh pemberi persetujuan kedua sebelum bahan terbit.
  - Unduhan Word per pengetahuan (`GET /exports/knowledge/{id}`) hanya untuk bahan terbit yang boleh dibaca pengunduh. Bahan bertanda ditolak server dengan 403 dan dicatat di audit, bukan hanya disembunyikan tombolnya.
  - Penanda tidak mengubah hak baca. SAVI AI tetap memakai isinya untuk menjawab pembaca yang berhak.
  - Contoh K9 kini *SIMULASI - Juknis Penetapan Hasil Lelang*: isi fiktif lengkap dan tidak bisa diunduh. Ini menggantikan contoh Juknis pada DEC-20261221-01. Penanda "hanya sampul" tetap tersedia, tetapi tidak dipakai data contoh mana pun.
- **Status:** CONFIRMED (mentor) untuk penyimpanan penuh, larangan unduh atas usulan ketua tim, dan SAVI boleh membaca; PROPOSED untuk rincian di atas
- **Dampak:** `modules/exports.py`, `modules/knowledge.py`, migrasi 0010, data contoh K9, detail pengetahuan, FR-64, FR-65, `data-classification.md`
- **ADR/BR terkait:** Tidak ada
- **Tindak lanjut:** Teks yang tampil di layar dan ringkasan buatan SAVI masih dapat disalin, dan ringkasan dapat diunduh sebagai Word. Mentor menjawab pada hari yang sama bahwa yang dilarang adalah mengunduh dokumen tertentu, tidak semua dokumen; penyalinan teks dan ringkasan tidak diminta dicegah. Dokumen yang tidak boleh disalin sama sekali memakai Dokumen Rahasia (ADR-020).

### DEC-20261223-01

- **Open question:** OQ-12 (alur persetujuan publikasi); OQ-25 dijawab sebagian (peran Kasi MP dan Kasubdit PMP dalam persetujuan)
- **Tanggal jawaban:** 2026-12-23
- **Sumber:** Jawaban mentor yang diteruskan project lead pada sesi kerja 2026-12-23: ketua tim wajib menyetujui, lalu Kasi MP atau Kasubdit PMP melengkapi, sehingga ada dua persetujuan.
- **Jawaban:** Pengetahuan terbit setelah dua persetujuan.
- **Keputusan:**
  - Tahap 1 (wajib): ketua tim pemilik, lewat permission baru `knowledge:endorse` pada `team_lead`, hanya untuk timnya sendiri.
  - Tahap 2: Kasi MP atau Kasubdit PMP, lewat `knowledge:publish`. Keduanya memakai role `knowledge_coordinator`; salah satu cukup.
  - Tahap 2 ditolak (409) selama tahap 1 belum ada. Kedua persetujuan harus dari orang yang berbeda dan bukan pengaju; aturan orang berbeda juga dijaga CHECK `two_approvals` di basis data (migrasi `0009_two_stage_approval`).
  - Pengembalian (REJECT) boleh pada tahap mana pun; pengajuan ulang mulai lagi dari ketua tim.
  - Notifikasi dan hitungan "Persetujuan menunggu" hanya muncul pada orang yang gilirannya.
- **Pengajuan oleh ketua tim (dikonfirmasi mentor, 2026-12-23):** bila pengaju adalah ketua tim pemilik, pengajuannya dihitung sebagai persetujuan ketua tim, sehingga tinggal tahap 2.
- **Status:** CONFIRMED (mentor) untuk dua persetujuan, urutannya, dan pengajuan oleh ketua tim; PROPOSED untuk pemetaan ke role sistem
- **Dampak:** `modules/approvals.py`, `modules/knowledge.py`, `modules/notifications.py`, `modules/dashboard.py`, `authz/catalog.py`, migrasi 0009, akun contoh `sim.lead.ppsun`, detail pengetahuan, antrean pemeriksaan, FR-13, BR-05, matriks permission
- **ADR/BR terkait:** BR-05, BR-06
- **Tindak lanjut:** Tim tanpa ketua tim terdaftar tidak dapat menerbitkan. Penunjukan ketua tiap tim (FR-51) harus lengkap sebelum uji coba.

### DEC-20261221-03

- **Open question:** Tidak ada (FR-46; kanal eksternal tetap mengikuti FR-55)
- **Tanggal jawaban:** 2026-12-21
- **Sumber:** Blueprint web v0.2 bagian 19 (notifikasi dalam aplikasi dahulu) dan pemeriksaan kelengkapan 2026-12-21: tombol lonceng di bilah atas hanya tampilan. Project lead meminta fitur ini dikerjakan dalam sesi kerja 2026-12-21.
- **Jawaban:** Lonceng menampilkan notifikasi milik pengguna yang masuk.
- **Keputusan:**
  - `GET /notifications` menghitung notifikasi setiap kali diminta, dari data yang boleh dibaca pemanggil. Tidak ada yang disimpan, ditandai sudah dibaca, atau dikirim ke luar aplikasi. Notifikasi hilang sendiri setelah pekerjaannya ditangani, sehingga tidak perlu kunci dedupe maupun penjadwal.
  - Isinya hanya milik pemanggil:
    - tugas yang ditugaskan kepadanya dan tindak lanjut miliknya yang terlambat, jatuh tempo hari ini, atau jatuh tempo dekat;
    - pengetahuan miliknya yang lewat jadwal tinjau atau segera ditinjau;
    - permintaan terbit yang menunggu keputusannya, tanpa permintaannya sendiri (pemisahan tugas);
    - keputusan atas permintaannya sendiri dalam 14 hari terakhir.
  - Judul pengetahuan pada notifikasi persetujuan hanya ditampilkan bila pemanggil boleh membacanya.
  - Urutan: merah (terlambat), kuning (hari ini, lewat jadwal tinjau, menunggu keputusan, dikembalikan), lalu biru.
  - Lonceng memuat ulang daftar setiap kali halaman berganti dan saat dibuka. Angka pada lonceng adalah jumlah notifikasi.
  - Tabel `notifications` dari skema awal belum dipakai. Tabel itu disiapkan untuk penanda sudah dibaca atau kanal Telegram bila kelak disetujui.
- **Status:** CONFIRMED (project lead) untuk notifikasi dalam aplikasi. Penanda sudah dibaca, pengingat email atau Telegram, dan jendela 14 hari tetap PROPOSED.
- **Dampak:** FR-46, permission-matrix, modul `notifications`, bilah atas (`notification-menu.tsx`)
- **ADR/BR terkait:** BR-12 (tenggat dihitung backend), BR-20 (tidak membocorkan judul), DEC-20261208-01
- **Tindak lanjut:** konfirmasi mentor apakah perlu penanda sudah dibaca dan pengingat di luar aplikasi.

### DEC-20261221-02

- **Open question:** OQ-29 (tampilan pencabutan sebagian) dan OQ-26 (status berlaku) tetap terbuka
- **Tanggal jawaban:** 2026-12-21
- **Sumber:** Deck proposal v2.5 (P1: relasi regulasi), blueprint web v0.2 bagian 10, dan Kompilasi Peraturan SUN: PMK 111/2024 Pasal 30 angka 2 sampai 4 (hal. 47) mencabut hanya pasal tertentu pada PMK 168/2019, PMK 165/2022, dan PMK 114/2023. Tabel `regulation_relations` sudah ada sejak migrasi awal tanpa API. Project lead meminta fitur ini dikerjakan dalam sesi kerja 2026-12-21.
- **Jawaban:** Keterkaitan antarentri pengetahuan dapat dicatat, dilihat, dan dihapus.
- **Keputusan:**
  - Kolom `scope_text` (paling banyak 255 karakter) ditambahkan lewat migrasi `0008_regulation_relation_scope`. Constraint unik lama diganti indeks unik yang ikut memuat cakupan, sehingga dua pencabutan sebagian dari sumber yang sama dengan cakupan berbeda dapat dicatat.
  - `POST /knowledge/{id}/relations` (tipe AMENDS, REVOKES, IMPLEMENTS, REFERENCES, SUPERSEDES; cakupan dan catatan opsional) dan `DELETE /knowledge/{id}/relations/{relationId}` memerlukan `knowledge:update` serta cakupan tulis tim pemilik entri sumber. Entri sumber harus berstatus draf, ditinjau, atau terbit; entri tujuan harus dapat dibaca pemanggil. Relasi ke diri sendiri ditolak, dan relasi yang sama persis menghasilkan 409 `RELATION_EXISTS`.
  - Audit mencatat `RELATION_ADD` dan `RELATION_REMOVE` beserta tipe, tujuan, dan cakupan.
  - Detail pengetahuan menampilkan relasi keluar dan masuk dari sudut pandang entri yang dibaca ("Dicabut sebagian oleh", "Melaksanakan", dan seterusnya). Relasi yang sisi lainnya tidak boleh dibaca pemanggil dihilangkan seluruhnya, sehingga judul maupun keberadaannya tidak bocor.
  - Relasi tidak pernah mengubah status siklus hidup maupun status hukum entri (BR-40, BR-42). Panel menyatakan hal itu kepada pembaca.
  - Data contoh: K10 *SIMULASI - Contoh Peraturan Pengganti Sebagian* (PSUN, Publik) mencabut sebagian K8 dengan cakupan "Pasal 10 ayat (2) (contoh)"; K1 melaksanakan K8; K9 (hanya sampul, Terbatas) merujuk K8.
- **Status:** CONFIRMED (project lead) untuk dikerjakan. Tampilan status hukum regulasi, kolom dasar relasi, dan target yang belum terpetakan tetap PROPOSED (OQ-26, OQ-29, OQ-30).
- **Dampak:** FR-16, BR-40, BR-42, permission-matrix, database-schema, logical-data-model, `knowledge.py`, store, detail Basis Pengetahuan
- **ADR/BR terkait:** BR-20 (tidak membocorkan keberadaan), BR-40 sampai BR-44
- **Tindak lanjut:** peringatan di jawaban SAVI bila sumbernya dicabut atau digantikan; pemetaan relasi sepuluh regulasi Kompilasi setelah status hukumnya divalidasi pemilik konten.

### DEC-20261221-01

- **Open question:** OQ untuk daftar dokumen yang hanya boleh disimpan sebagai sampul/metadata tetap terbuka (notulen 2026-10-06 bagian 15)
- **Tanggal jawaban:** 2026-12-21
- **Sumber:** Notulen rapat 2026-10-06 bagian 4.2 dan butir keputusan 5: dokumen sangat sensitif, misalnya Juknis Penetapan Hasil Lelang, hanya direpresentasikan dengan halaman sampul/metadata. Blueprint web v0.2 menyebutnya `METADATA_ONLY`. Project lead meminta fitur ini dikerjakan dalam sesi kerja 2026-12-21.
- **Jawaban:** Entri pengetahuan dapat ditandai "hanya sampul dan metadata".
- **Keputusan:** Kolom `metadata_only` (boolean, bawaan `false`) ditambahkan ke `knowledge_entries` lewat migrasi `0007_knowledge_metadata_only`. Ini penanda terpisah dari tingkat klasifikasi, sehingga dokumen terbatas maupun rahasia tetap bisa sekaligus berstatus hanya sampul. Entri seperti ini:
  - tidak pernah menampilkan isi per bagian;
  - tidak pernah menjadi sumber SAVI AI, karena `RetrievalService.authorized_entries` menyaringnya, juga bila ada bagian teks yang terlanjur masuk;
  - di Pencarian hanya cocok lewat judul, dengan cuplikan tetap "Isi dokumen tidak disimpan di SUNOVATE";
  - keterangan sampulnya paling banyak 300 karakter, saat dibuat maupun diubah;
  - pembuatannya tercatat di audit dengan `metadataOnly: true`.

  Hak baca tetap mengikuti tim, klasifikasi, dan cakupan berbagi seperti entri lain. Penanda dipasang saat membuat entri (`metadataOnly` di `POST /knowledge`) dan tidak dapat diubah lewat `PATCH`. Data contoh K9 (*SIMULASI - Juknis Penetapan Hasil Lelang (sampul)*, PSUN, Terbatas) menunjukkan perilakunya.
- **Status:** CONFIRMED (project lead) untuk dikerjakan. Daftar jenis dokumen yang wajib hanya sampul, dasar penetapannya, dan siapa yang berwenang menandainya tetap PROPOSED sampai ditetapkan mentor dan ketua tim. Untuk Juknis Penetapan Hasil Lelang digantikan DEC-20261223-02.
- **Dampak:** FR-64, database-schema, `knowledge.py`, `search.py`, `hermes/retrieval.py`, Basis Pengetahuan, Pencarian, dokumen secure-document-viewer
- **ADR/BR terkait:** BR-04 (hanya bahan terbit yang dibaca SAVI), ADR-020 (dokumen RAHASIA, terpisah dari aturan ini)
- **Tindak lanjut:** formulir pembuatan entri hanya sampul di antarmuka; daftar jenis dokumen dari mentor dan ketua tim.

### DEC-20261218-01

- **Open question:** Tidak ada (persiapan demo)
- **Tanggal jawaban:** 2026-12-18
- **Sumber:** Pemeriksaan tampilan sebelum demo: karena tanggal data contoh tetap (sekitar 1 Okt 2026), pada Desember seluruh tugas, tindak lanjut, dan jadwal tinjau tampil "Terlambat". Project lead meminta tanggal data contoh mengikuti hari demo.
- **Jawaban:** Tanggal data contoh mengikuti kalender saat SUNOVATE berjalan dengan data contoh.
- **Keputusan:** Semua tanggal dan waktu data contoh ditulis relatif terhadap tanggal acuan 2026-10-01. `build_dataset(anchor)` menggeser semuanya dengan selisih hari yang sama; runtime data contoh memakai tanggal jam sistem saat server dinyalakan, sedangkan test tetap memakai tanggal acuan sehingga hasilnya tidak berubah. Campuran status (terlambat, jatuh tempo dekat, aman; lewat jadwal tinjau dan segera ditinjau) karenanya sama pada hari apa pun. Seed PostgreSQL tidak berubah. Tanggal tinjau K1 dipindah ke 25 Sep 2026 (lewat jadwal) supaya setiap akun demo melihat kedua tanda tinjau ulang.
- **Status:** CONFIRMED (project lead)
- **Dampak:** `store/dataset.py`, `context.py`, naskah demo babak 4
- **ADR/BR terkait:** DEC-20261208-01
- **Tindak lanjut:** jalankan ulang SUNOVATE pada pagi hari demo agar tanggal mengikuti hari itu.

### DEC-20261208-01

- **Open question:** Tidak ada (permintaan rapat 2026-10-06; terkait OQ-13 untuk kebijakan retensi)
- **Tanggal jawaban:** 2026-12-08
- **Sumber:** Notulen rapat 2026-10-06 meminta alur review berkala agar pengetahuan yang usang diperbarui atau diarsipkan; project lead meminta sisa permintaan itu dikerjakan dalam sesi kerja 2026-12-08.
- **Jawaban:** Setiap entri pengetahuan dapat diberi tanggal tinjau ulang berikutnya.
- **Keputusan:** Kolom `next_review_date` ditambahkan ke `knowledge_entries` (migrasi `0006_knowledge_review_date`). Status tinjau dihitung dari tanggal hari ini: lewat jadwal, segera ditinjau (30 hari atau kurang), atau terjadwal; entri yang sudah diganti atau diarsipkan tidak dihitung. Tanggal dapat diisi saat membuat draf, dan diubah lewat `POST /knowledge/{id}/review-schedule` oleh pemegang `knowledge:update` dalam cakupan tulis tim pemilik, juga untuk entri terbit karena hanya jadwal yang berubah, bukan isi atau klasifikasi. Tanggal harus setelah hari ini dan paling jauh lima tahun. Audit mencatat `SCHEDULE_REVIEW` atau `REVIEW_CONFIRMED` dengan tanggal lama dan baru saja. Tidak ada periode tinjau baku yang dipasang otomatis.
- **Status:** CONFIRMED (project lead) untuk dikerjakan. Periode tinjau per jenis pengetahuan, jendela peringatan 30 hari, dan siapa yang wajib meninjau tetap PROPOSED sampai ditetapkan mentor.
- **Dampak:** FR-63, permission-matrix, database-schema, data-quality, `knowledge.py`, `dashboard.py`, Basis Pengetahuan, Ringkasan
- **ADR/BR terkait:** ADR-015 (revisi optimistis)
- **Tindak lanjut:** periode tinjau baku per jenis pengetahuan dari mentor; pengingat lewat notifikasi atau email bila diminta.

### DEC-20261207-01

- **Open question:** Tidak ada (pelaksanaan DEC-20261111-02 dan permintaan rapat 2026-10-06)
- **Tanggal jawaban:** 2026-12-07
- **Sumber:** Arahan project lead dalam sesi kerja 2026-12-07 agar tiga tugas administratif SAVI yang belum ada dikerjakan untuk demo akhir Desember 2026, sekaligus permintaan dari notulen rapat 2026-10-06 (format close out note satu lembar, templat catatan keputusan dan rapat, pencegahan unggahan berulang).
- **Jawaban:** Dikerjakan sekarang, tanpa menunggu pemilihan model AI.
- **Keputusan:** Draf notulen dan tindak lanjut, nota dinas atau surat, close out note, dan ringkasan dokumen disusun dengan aturan dari isian pegawai atau dari isi dokumen yang boleh dibacanya, tanpa model AI, sehingga tidak menambah isi yang tidak ada di sumber. Bagian dokumen yang berbunyi seperti perintah ke AI tidak ikut diringkas. Simpan draf pengetahuan ditolak bila isi yang sama sudah terdaftar; judul entri yang sudah ada hanya disebut bila boleh dibaca pemanggil. Jenis Close out note, Catatan keputusan, dan Pengetahuan narasumber dapat dipilih di Periksa isi dokumen.
- **Status:** CONFIRMED (project lead) untuk dikerjakan. Format nota dinas, notulen, dan close out note tetap PROPOSED sampai mentor menetapkan format baku.
- **Dampak:** FR-61, FR-62, permission-matrix, `savi_tasks.py`, `knowledge.py`, halaman SAVI AI, Periksa isi dokumen
- **ADR/BR terkait:** ADR-004
- **Tindak lanjut:** format baku dari mentor; peningkatan isi draf dengan model AI setelah model ditetapkan; tanggal tinjau ulang pengetahuan (alur review berkala rapat 2026-10-06).

### DEC-20261113-01

- **Open question:** Tidak ada (perluasan integrasi)
- **Tanggal jawaban:** 2026-11-13
- **Sumber:** Arahan mentor yang diteruskan project lead pada 2026-11-13: SUNOVATE mendukung ekosistem Microsoft. Dari empat tingkat yang ditawarkan tim, project lead memilih keempatnya: berkas Word dan Excel dari SAVI, masuk dengan akun Microsoft kantor, Outlook dan Teams (kalender dan rapat), serta SharePoint dan OneDrive (dokumen). Apakah kantor memakai Microsoft 365 online belum diketahui. Pada hari yang sama project lead juga menyetujui bahwa kemampuan tambahan SAVI dibangun di dalam SUNOVATE dengan izin dan audit sendiri, bukan lewat konektor, plugin, atau hook Hermes Agent.
- **Jawaban:** Keempat tingkat dukungan Microsoft masuk lingkup.
- **Keputusan:** Tingkat 1 (berkas Office yang dibuat SUNOVATE sendiri) dikerjakan sekarang karena tidak menyentuh akun atau data di luar SUNOVATE. Tingkat 2 (SSO Microsoft Entra ID) dan tingkat 3 (Microsoft Graph untuk Outlook, Teams, SharePoint, OneDrive) menunggu konfirmasi pemakaian Microsoft 365, pendaftaran aplikasi di tenant Kemenkeu dengan persetujuan admin TIK, dan kebijakan data karena SUNOVATE akan membaca email, rapat, dan dokumen pegawai. Integrasi dibangun di dalam SUNOVATE dengan otorisasi, audit, dan izin minimal.
- **Status:** CONFIRMED (mentor, diteruskan project lead) untuk lingkup. Tingkat 2 dan 3: NEEDS TIK APPROVAL.
- **Dampak:** FR-62, `savi_tasks` (unduh Word), integration-boundaries, hermes-agent-setup
- **ADR/BR terkait:** ADR-004
- **Tindak lanjut:** menanyakan ke TIK lewat mentor apakah Kemenkeu memakai Microsoft 365 dan bagaimana prosedur pendaftaran aplikasi di tenant; menyiapkan permohonan TIK berisi izin Microsoft Graph minimal yang diminta.

### DEC-20261113-02

- **Open question:** OQ-36, OQ-43
- **Tanggal jawaban:** 2026-11-13
- **Sumber:** Pesan mentor yang diteruskan project lead pada 2026-11-13. Sebelumnya, pada 2026-11-12, mentor menyebut Mas Ajib dapat membantu memeriksa lima skenario lelang, dan tim menyiapkan lembar periksa berisi jawaban draf untuk disetujui. Mentor kemudian menyatakan cara itu tidak tepat: soal data lelang yang berbeda sudah diatur di Buku Biru, skenario perlu dicek ke sana terlebih dahulu, lalu dibahas lewat wawancara bersama Rizka dengan Mas Ajib atau Mas Agni.
- **Jawaban:** Validasi isi skenario lelang dilakukan dengan (1) mencocokkan ke Buku Biru, (2) wawancara bersama Rizka dengan Mas Ajib atau Mas Agni untuk bagian yang tidak tercakup Buku Biru.
- **Keputusan:** Lembar periksa tidak dikirim. Jawaban skenario disusun ulang dari Buku Biru dan hasil wawancara; narasumber dicatat sebagai pemeriksa sesuai gerbang promosi di `sme-question-validation.md`. Buku Biru adalah dokumen internal yang belum dipindai; salinannya tidak boleh masuk repository publik dan penggunaannya sebagai bahan pengecekan dengan bantuan AI menunggu izin (OQ-43). Semua kasus tetap `BLOCKED` dari runtime.
- **Status:** CONFIRMED (mentor, diteruskan project lead)
- **Dampak:** `sme-question-validation.md`, `sme_question_intake.json` (belum diubah), OQ-36
- **ADR/BR terkait:** ADR-004, ADR-014
- **Tindak lanjut:** memindai bagian Buku Biru yang relevan setelah izin; panduan wawancara disusun setelah Buku Biru dicek agar tidak menanyakan hal yang sudah tertulis.

### DEC-20261113-03

- **Open question:** OQ-11
- **Tanggal jawaban:** 2026-11-13
- **Sumber:** Pesan mentor yang diteruskan project lead: spesifikasi rata-rata laptop kantor adalah Intel Core i5, dan uji coba dilakukan di komputer mentor yang dijadikan server.
- **Jawaban:** Uji coba pertama SUNOVATE dan model AI lokal SAVI dilakukan di komputer mentor (laptop kelas i5).
- **Keputusan:** Uji mengikuti `docs/11-operations/office-server-trial.md`: cek komputer dengan `scripts/ops/cek-komputer-server-savi.ps1` (hanya membaca), Jalur A (SUNOVATE langsung ke model lokal lewat Ollama) lebih dulu, lalu Jalur B (lewat Hermes Agent, syarat konteks 64.000 token) bila kecepatan memadai. Hanya data contoh; SUNOVATE hanya diakses dari komputer itu sendiri; pemasangan program atas izin mentor dan TIK.
- **Status:** CONFIRMED (mentor, diteruskan project lead) untuk lokasi uji. Hasil uji: OPEN.
- **Dampak:** OQ-11, hermes-agent-setup, office-server-trial
- **ADR/BR terkait:** ADR-004
- **Tindak lanjut:** mencatat hasil skrip pengecekan dan lima pertanyaan uji, lalu menetapkan model untuk demo akhir Desember 2026.

### DEC-20261124-01

- **Open question:** Tidak ada (istilah antarmuka)
- **Tanggal jawaban:** 2026-11-24
- **Sumber:** Jawaban mentor melalui WhatsApp pada 2026-11-24 pukul 14.12, diteruskan project lead, atas pertanyaan pilihan istilah "Output kerja" atau "Keluaran kerja", "Milestone" atau "Target antara", dan "Yield SUN" atau "Imbal hasil (yield) SUN".
- **Jawaban:** Output, Milestone, Yield.
- **Keputusan:** Ketiga istilah tetap dipakai di antarmuka SUNOVATE sebagaimana lazim di lingkungan Kemenkeu dan DJPPR. Istilah yang dibakukan tim tanpa perubahan makna: "reviu" dan "pereviu" (bukan review/reviewer), "penanggung jawab" (bukan PIC), "masuk" (bukan login), dan "Ringkasan" untuk halaman utama setelah masuk. Kutipan peraturan tetap memakai istilah sah pada sumbernya, misalnya "imbal hasil" dalam PMK.
- **Status:** CONFIRMED (mentor, diteruskan project lead)
- **Dampak:** `content-language.md`, teks antarmuka
- **ADR/BR terkait:** Tidak ada
- **Tindak lanjut:** Tidak ada

### DEC-20261127-01

- **Open question:** Tidak ada (keamanan berkas unggahan)
- **Tanggal jawaban:** 2026-11-27
- **Sumber:** Arahan project lead dalam sesi kerja 2026-11-27 agar isi tersembunyi pada PDF, Word, dan dokumen lain diantisipasi sehingga berkas benar-benar bersih.
- **Jawaban:** Isi tersembunyi atau aktif dalam berkas unggahan tidak boleh lolos dalam bentuk apa pun.
- **Keputusan:** Berkas yang memuat teks Word tersembunyi, lembar/baris/kolom Excel tersembunyi, format sel `;;;`, karakter pembalik arah, karakter tag Unicode, atau karakter kendali, JavaScript/aksi otomatis/berkas sisipan PDF, objek OLE/ActiveX, templat atau gambar dari luar (tautan web biasa tetap boleh), perintah DDE, atau deklarasi DTD XML dikarantina seluruhnya. Karakter lebar-nol dibuang. Ini menggantikan perilaku sebelumnya yang tetap membaca isi lembar tersembunyi agar diperiksa pendeteksi instruksi; tujuan itu tetap terpenuhi karena isi tersembunyi kini tidak dapat masuk sama sekali.
- **Status:** CONFIRMED (project lead)
- **Dampak:** `hermes/document_extraction.py`, `ingestion-pipeline.md`, `backend-testing.md`, `security-testing.md`, `acceptance-criteria.md`, fixture evaluasi ekstraksi
- **ADR/BR terkait:** Tidak ada
- **Tindak lanjut:** Dikonfirmasikan kepada mentor bersama ringkasan perubahan; pemeriksaan berlaku juga untuk ekstraksi produksi bila kelak dirancang.
### DEC-20261202-01

- **Open question:** Tidak ada (tampilan web)
- **Tanggal jawaban:** 2026-12-02
- **Sumber:** Arahan project lead dalam sesi kerja 2026-12-02 agar wireframe Figma WEB-SUN digabungkan ke frontend tanpa merombak penuh, termasuk foto gedung DJPPR; pilihan warna dijawab project lead pada sesi yang sama.
- **Jawaban:** Tata letak wireframe dipakai, warna tetap memakai token terkunci.
- **Keputusan:** Unsur tata letak wireframe diterapkan sebagai lapisan gaya `wireframe.css` di atas tampilan yang ada, dengan perubahan markup kecil (wordmark, ikon cari, label pil, tombol kepala tabel, kartu konteks halaman masuk). Warna teal dan gradasi wireframe diganti navy, emas, putih, dan abu; aturan tanpa gradasi tetap berlaku. Foto gedung DJPPR dari aset wireframe dipakai sebagai latar halaman masuk dalam versi hitam putih yang sudah dikaburkan, tertutup kartu navy 90%.
- **Status:** CONFIRMED (project lead)
- **Dampak:** `apps/web/src/app/wireframe.css`, `layout.tsx`, `page.tsx`, `login/page.tsx`, `dashboard/page.tsx`, `components/app-shell.tsx`, `public/brand/gedung-djppr.jpg`, `design-system.md`
- **ADR/BR terkait:** Tidak ada
- **Tindak lanjut:** Penggunaan teal (warna logo DSUN) sebagai token baru hanya bila disetujui mentor; paginasi tabel mengikuti wireframe bila jumlah data contoh bertambah.


## Related Documents

- [architecture-decisions](../03-architecture/architecture-decisions.md)
- [change-management](change-management.md)
- [risk-register](risk-register.md)
- [open-questions](../00-project/open-questions.md)
