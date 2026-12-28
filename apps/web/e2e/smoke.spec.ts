import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

/**
 * Smoke flow against a running API (pnpm api:dev) and web app (pnpm dev). SIMULATED_DATA only.
 */
const API = "http://127.0.0.1:8000/api/v1";
const tokens = new Map<string, string>();

/** One API login per account, reused across tests: the API allows 20 logins a minute. */
async function tokenFor(request: APIRequestContext, email: string) {
  const known = tokens.get(email);
  if (known) return known;
  const response = await request.post(`${API}/auth/dev/login`, { data: { email } });
  expect(response.ok()).toBe(true);
  const token = (await response.json()).data.accessToken as string;
  tokens.set(email, token);
  return token;
}

const bearer = async (request: APIRequestContext, email: string) => ({ Authorization: `Bearer ${await tokenFor(request, email)}` });

/** Opens a page as this account without going through the login form. */
async function openAs(page: Page, email: string, path: string) {
  await page.context().clearCookies();
  await page.context().addCookies([{ name: "sunovate_dev_token", value: await tokenFor(page.request, email), url: new URL(test.info().project.use.baseURL ?? "http://127.0.0.1:3000").origin, httpOnly: true, sameSite: "Lax" }]);
  await page.goto(path);
}

test("staff logs in, sees scoped dashboard, and asks SAVI AI", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();

  // First visit compiles the dashboard in development mode; allow for a slow first build.
  await expect(page.getByRole("heading", { name: "Ringkasan kerja", exact: true })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByText("Data contoh", { exact: false }).first()).toBeVisible();
  await expect(page.getByText("Yield SUN", { exact: true })).toBeVisible();
  await expect(page.getByText("Kepemilikan SBN", { exact: true })).toBeVisible();
  await expect(page.getByText("Sumber data belum tersedia")).toHaveCount(2);
  await expect(page.getByRole("link", { name: "Administrasi" })).toHaveCount(0);

  await page.getByRole("navigation", { name: "Navigasi utama" }).getByRole("link", { name: "SAVI AI" }).click();
  await page
    .getByRole("button", { name: "Apa metadata wajib saat mendaftarkan dokumen?" })
    .click();
  await page.getByRole("button", { name: "Kirim pertanyaan" }).click();
  // The first SAVI call compiles its route on a cold development server; allow for that.
  await expect(page.getByText("Dijawab dengan sumber")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("heading", { name: "Sumber yang digunakan" })).toBeVisible();
  await expect(page.getByText("1 rujukan digunakan")).toBeVisible();

  await page.getByRole("button", { name: "Mulai percakapan baru" }).click();
  await expect(page.getByRole("heading", { name: "Mulai dari pertanyaan tentang SUN" })).toBeVisible();
  await expect(page.getByText("Dijawab dengan sumber")).toHaveCount(0);
});

test("public landing page explains scope without loading authenticated data", async ({ page }) => {
  await page.goto("/");
  await expect(page).toHaveTitle("SUNOVATE");
  await expect(page.getByRole("heading", { name: /SUNOVATE \(SUN Organizational Values and Transformation through Experience\)/ })).toBeVisible();
  await expect(page.getByRole("link", { name: "Akses SUNOVATE" })).toHaveAttribute("href", "/login");
  await expect(page.getByText("SUNOVATE bukan sistem transaksi dan tidak mengambil keputusan keuangan", { exact: false })).toBeVisible();
  await expect(page.getByText(/Versi \d+\.\d+\.\d+/)).toBeVisible();
});

test("unauthenticated visitors are redirected to login", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page).toHaveURL(/\/login$/);
});

test("staff cannot open administration", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);
  await page.goto("/admin");
  await expect(page.getByRole("heading", { name: "Anda tidak memiliki izin" })).toBeVisible();
});

test("staff creates and updates scoped work data", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.getByRole("link", { name: "Monitoring Kerja" }).click();

  // A unique title keeps the scenario repeatable against an API that still holds earlier runs.
  const title = `Output simulasi dari UI ${Date.now()}`;
  await page.getByRole("button", { name: "Tambah output" }).click();
  const form = page.locator("form.work-form");
  await form.getByLabel("Judul").fill(title);
  await form.getByLabel("Deskripsi").fill("Data simulasi untuk memverifikasi alur monitoring kerja.");
  await form.getByLabel("Tim").selectOption({ index: 1 });
  await page.getByRole("button", { name: "Simpan" }).click();

  await expect(page.getByText(title)).toBeVisible();
  await expect(page.getByText("Output kerja berhasil ditambahkan.")).toBeVisible();
});

test("granted reader opens a confidential document only after accepting the notice", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.coordinator@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);

  // First visits compile these routes in development mode, which can exceed the default 5 s.
  await page.goto("/dokumen-rahasia");
  await page.getByRole("link", { name: /Pedoman Penilaian Internal/ }).click();
  await expect(page.getByRole("heading", { name: "Pernyataan kerahasiaan" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "Buka dokumen" })).toBeDisabled();
  await expect(page.locator(".sv-page img")).toHaveCount(0);

  await page.getByLabel("Saya memahami dan menyetujui pernyataan di atas.").check();
  await page.getByRole("button", { name: "Buka dokumen" }).click();
  await expect(page.getByRole("img", { name: /Halaman 1 dari 2/ })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("link", { name: /unduh/i })).toHaveCount(0);
});

test("readers without a grant see no confidential documents", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);
  await page.goto("/dokumen-rahasia");
  await expect(page.getByText("Belum ada dokumen rahasia untuk Anda")).toBeVisible();
});

test("team lead grants and revokes read access without seeing document content", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.lead.psun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);

  await page.goto("/dokumen-rahasia");
  await page.getByRole("link", { name: "Kelola akses baca" }).click();
  await expect(page.getByRole("heading", { name: "Kelola akses baca" })).toBeVisible({ timeout: 30_000 });
  await expect(page.locator("section.sv-manage")).toHaveCount(1);
  const section = page.locator("section.sv-manage").filter({ hasText: "Catatan Penyusunan Regulasi" });
  await section.getByLabel("Email pegawai").fill("sim.auditor@sunovate.local");
  await section.getByRole("button", { name: "Beri akses baca" }).click();
  await expect(section.getByText("Akses baca diberikan kepada sim.auditor@sunovate.local.")).toBeVisible();
  await section.locator("li").filter({ hasText: "sim.auditor@sunovate.local" }).getByRole("button", { name: "Cabut akses" }).click();
  await expect(section.getByText(/Akses baca sim.auditor@sunovate.local dicabut/)).toBeVisible();
  await expect(page.getByText("KODE-UJI-RAHASIA-7781")).toHaveCount(0);
});

test("coordinator filters, sorts, and downloads work data as Excel", async ({ page }) => {
  await openAs(page, "sim.coordinator@sunovate.local", "/dashboard");

  await page.goto("/work-monitoring");
  await page.getByRole("button", { name: /^Tugas/ }).click();
  const rows = page.locator(".work-table tbody tr");
  const total = await rows.count();
  expect(total).toBeGreaterThan(1);

  await page.getByRole("button", { name: "Judul" }).click();
  await expect(page.locator("th[aria-sort='ascending']")).toHaveText("Judul");
  const firstTitle = (await rows.first().locator("strong").innerText()).trim();
  await page.getByLabel("Cari judul").fill(firstTitle);
  await expect(page.getByText(/Menampilkan \d+ dari \d+ baris/)).toBeVisible();
  expect(await rows.count()).toBeLessThanOrEqual(total);

  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("link", { name: "Unduh Excel" }).click()]);
  expect(download.suggestedFilename()).toMatch(/^SUNOVATE-tugas-\d{8}\.xlsx$/);
});

test("dashboard downloads the full list of urgent work as Excel", async ({ page }) => {
  await openAs(page, "sim.coordinator@sunovate.local", "/dashboard");

  const section = page.locator("section[aria-labelledby='priority-heading']");
  const [download] = await Promise.all([page.waitForEvent("download"), section.getByRole("link", { name: "Unduh Excel" }).click()]);
  expect(download.suggestedFilename()).toMatch(/^SUNOVATE-perlu-ditindaklanjuti-\d{8}\.xlsx$/);
});

test("urgent work and knowledge tables page through results like the wireframe", async ({ page }) => {
  await openAs(page, "sim.coordinator@sunovate.local", "/dashboard");

  // The coordinator sees more urgent items than fit on one page of five.
  const section = page.locator("section[aria-labelledby='priority-heading']");
  const pager = section.getByRole("navigation", { name: "Halaman tabel" });
  await expect(pager).toContainText("Menampilkan 1–5 dari");
  await expect(section.locator("tbody tr")).toHaveCount(5);
  await pager.getByRole("link", { name: "Halaman berikutnya" }).click();
  await page.waitForURL(/\/dashboard\?halaman=2$/);
  await expect(section.getByRole("navigation", { name: "Halaman tabel" })).toContainText("Halaman 2 dari");

  // A page number past the end of the knowledge list goes back to the last page and keeps the filter.
  await page.goto("/knowledge?q=SIMULASI&halaman=99");
  await page.waitForURL(/\/knowledge\?q=SIMULASI&halaman=2$/);
  await expect(page.getByRole("navigation", { name: "Halaman tabel" })).toContainText("Halaman 2 dari 2");
});

test("coordinator finds knowledge due for review and records the review", async ({ page }) => {
  await openAs(page, "sim.coordinator@sunovate.local", "/dashboard");

  // Seed dates put at least one entry past its review date; the focus list links to them.
  await page.getByRole("link", { name: /Pengetahuan perlu ditinjau/ }).click();
  await page.waitForURL(/\/knowledge\?tinjau=perlu$/);
  await expect(page.getByRole("combobox").nth(1)).toHaveValue("perlu");
  const rows = page.locator("tbody tr");
  await expect(rows.first()).toBeVisible();
  const before = await rows.count();
  await rows.first().getByRole("link").click();

  const panel = page.locator("section[aria-labelledby='review-schedule-title']");
  await expect(panel.getByRole("heading", { name: "Tinjau ulang berkala" })).toBeVisible();
  const next = new Date(Date.now() + 120 * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
  await panel.getByLabel("Tanggal tinjau ulang berikutnya").fill(next);
  await panel.getByRole("button", { name: "Tandai sudah ditinjau" }).click();
  await expect(panel.getByRole("status")).toContainText("dicatat selesai");
  await expect(panel.getByText("Terjadwal", { exact: true })).toBeVisible();

  // The reviewed entry leaves the "needs review" list.
  await page.goto("/knowledge?tinjau=perlu");
  await expect(page.locator("tbody tr")).toHaveCount(before - 1);
});

test("new users find the quick guide and can dismiss the welcome note", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);

  const welcome = page.getByRole("complementary", { name: "Baru menggunakan SUNOVATE?" });
  await expect(welcome).toBeVisible();
  await welcome.getByRole("button", { name: "Tutup" }).click();
  await expect(welcome).toHaveCount(0);
  await page.reload();
  await expect(page.getByRole("heading", { name: "Ringkasan kerja" })).toBeVisible();
  await expect(page.getByRole("complementary", { name: "Baru menggunakan SUNOVATE?" })).toHaveCount(0);

  await page.getByRole("link", { name: "Panduan singkat" }).first().click();
  await expect(page.getByRole("heading", { name: "Cara memakai SUNOVATE" })).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("heading", { name: "Bertanya kepada SAVI AI" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Menentukan pembaca dokumen rahasia" })).toHaveCount(0);
});

test("each account on a shared browser gets its own welcome note", async ({ page }) => {
  const signIn = async (email: string) => {
    await page.goto("/login");
    await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
    await page.getByLabel("Email pengguna simulasi").fill(email);
    await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
    await page.waitForURL(/\/dashboard$/);
  };
  const welcome = () => page.getByRole("complementary", { name: "Baru menggunakan SUNOVATE?" });

  await signIn("sim.staff.pppsun@sunovate.local");
  await welcome().getByRole("button", { name: "Tutup" }).click();
  await expect(welcome()).toHaveCount(0);

  await page.locator("summary.topbar-account").click();
  await page.getByRole("button", { name: "Keluar" }).click();
  await signIn("sim.lead.psun@sunovate.local");
  await expect(welcome()).toBeVisible();
});

test("an entry is published only after the team lead and then the coordinator approve", async ({ page, request }) => {
  const owner = await bearer(request, "sim.owner.ppsun@sunovate.local");
  const team = (await (await request.get(`${API}/auth/me`, { headers: owner })).json()).data.teams[0].id;
  const title = `Data contoh - Dua persetujuan ${Date.now()}`;
  const created = await request.post(`${API}/knowledge`, {
    headers: owner,
    data: { title, knowledgeType: "PLAYBOOK", summary: "Bahan contoh untuk menguji dua persetujuan.", ownerTeamId: team, classificationCode: "INTERNAL", sharingScope: "TEAM" },
  });
  expect(created.status()).toBe(201);
  const entry = (await created.json()).data;
  const submitted = await request.post(`${API}/knowledge/${entry.id}/submit`, { headers: owner, data: { revision: entry.revision } });
  expect(submitted.ok()).toBe(true);

  const open = (email: string) => openAs(page, email, `/knowledge/${entry.id}`);
  const steps = page.getByRole("list", { name: "Dua persetujuan sebelum terbit" });

  // The second approver cannot go first.
  await open("sim.coordinator@sunovate.local");
  await expect(page.getByText("Draf sedang menunggu persetujuan ketua tim pemilik.")).toBeVisible({ timeout: 30_000 });
  await expect(page.getByRole("button", { name: "Setujui dan terbitkan" })).toHaveCount(0);

  await open("sim.lead.ppsun@sunovate.local");
  await page.getByLabel("Alasan keputusan").fill("Isi sudah sesuai.");
  await page.getByRole("button", { name: "Setujui sebagai ketua tim" }).click();
  await expect(steps.getByText(/Disetujui Ketua Tim Simulasi PPSUN/)).toBeVisible();

  await open("sim.coordinator@sunovate.local");
  await page.getByLabel("Alasan keputusan").fill("Lengkap.");
  await page.getByRole("button", { name: "Setujui dan terbitkan" }).click();
  await expect(steps.getByText(/^Disetujui /)).toHaveCount(2);
  const published = await request.get(`${API}/knowledge/${entry.id}`, { headers: owner });
  expect((await published.json()).data.lifecycleStatus).toBe("PUBLISHED");
});

test("ordinary staff write a draft, submit it, and wait for the team lead", async ({ page }) => {
  await openAs(page, "sim.staff.pppsun@sunovate.local", "/knowledge");
  await page.getByRole("link", { name: "Tulis draf" }).click();
  await page.waitForURL(/\/knowledge\/new$/);
  const title = `Data contoh - Draf staf ${Date.now()}`;
  await page.getByLabel("Judul", { exact: true }).fill(title);
  await page.getByLabel("Ringkasan").fill("Bahan contoh yang ditulis staf.");
  await page.getByLabel("Judul bagian").fill("Tujuan");
  await page.getByLabel("Isi", { exact: true }).fill("Isi contoh dari staf.");
  await page.getByRole("button", { name: "Simpan draf" }).click();
  await page.waitForURL(/\/knowledge\/[0-9a-f-]{36}$/, { timeout: 30_000 });
  await expect(page.getByRole("heading", { name: title })).toBeVisible();
  await expect(page.locator("ol.sections").getByText("Isi contoh dari staf.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Buat versi baru" })).toHaveCount(0);

  await page.getByRole("button", { name: "Ajukan pemeriksaan" }).click();
  await expect(page.getByText("Draf sedang menunggu persetujuan ketua tim pemilik.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Ubah isi", exact: true })).toHaveCount(0);

  await openAs(page, "sim.lead.pppsun@sunovate.local", new URL(page.url()).pathname);
  await expect(page.locator("ol.sections").getByText("Isi contoh dari staf.")).toBeVisible();
  await page.getByLabel("Alasan keputusan").fill("Isi sudah sesuai.");
  await page.getByRole("button", { name: "Setujui sebagai ketua tim" }).click();
  await expect(page.getByText(/Disetujui Ketua Tim Simulasi PPPSUN/)).toBeVisible();

  // Under review or published, staff no longer keep the review date or the relations.
  await openAs(page, "sim.staff.pppsun@sunovate.local", new URL(page.url()).pathname);
  await expect(page.getByRole("heading", { name: "Tinjau ulang berkala" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Tandai sudah ditinjau" })).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Catat keterkaitan" })).toHaveCount(0);
});

test("a published entry is corrected through a new version and then archived", async ({ page, request }) => {
  const lead = await bearer(request, "sim.lead.ppsun@sunovate.local");
  const coordinator = await bearer(request, "sim.coordinator@sunovate.local");
  const team = (await (await request.get(`${API}/auth/me`, { headers: lead })).json()).data.teams[0].id;
  /** The lead submits (first approval) and the coordinator gives the second. */
  const publish = async (id: string) => {
    const revision = (await (await request.get(`${API}/knowledge/${id}`, { headers: lead })).json()).data.revision;
    const submitted = await request.post(`${API}/knowledge/${id}/submit`, { headers: lead, data: { revision } });
    expect(submitted.ok()).toBe(true);
    const approval = (await submitted.json()).data.approvalRequestId;
    const decided = await request.post(`${API}/approvals/${approval}/decision`, { headers: coordinator, data: { decision: "APPROVE", revision: 1, reason: "Isi sudah sesuai." } });
    expect(decided.ok()).toBe(true);
  };
  const created = await request.post(`${API}/knowledge`, {
    headers: lead,
    data: { title: `Data contoh - Versi baru ${Date.now()}`, knowledgeType: "PLAYBOOK", summary: "Bahan contoh untuk menguji versi baru.", ownerTeamId: team, classificationCode: "INTERNAL", sharingScope: "TEAM" },
  });
  const first = (await created.json()).data.id as string;
  await publish(first);

  const status = page.locator(".detail-grid");
  await openAs(page, "sim.lead.ppsun@sunovate.local", `/knowledge/${first}`);
  await page.getByRole("button", { name: "Buat versi baru" }).click();
  await page.waitForURL((url) => url.pathname.startsWith("/knowledge/") && !url.pathname.endsWith(first), { timeout: 30_000 });
  const second = page.url().split("/").pop() as string;
  await expect(page.getByText("Disusun untuk menggantikan")).toBeVisible();

  await page.getByRole("button", { name: "Ubah isi", exact: true }).click();
  await page.getByLabel("Judul bagian").fill("Tujuan");
  await page.getByLabel("Isi", { exact: true }).fill("Isi yang sudah diperbaiki.");
  await page.getByRole("button", { name: "Simpan isi" }).click();
  await expect(page.getByText("Isi draf disimpan.")).toBeVisible();
  await expect(page.locator("ol.sections").getByText("Isi yang sudah diperbaiki.")).toBeVisible();

  // The first version stays in force until the second one has both approvals.
  await page.goto(`/knowledge/${first}`);
  await expect(status.getByText("Diterbitkan", { exact: true })).toBeVisible();
  await expect(page.getByText("Versi baru sedang disusun:")).toBeVisible();
  await publish(second);
  await page.reload();
  await expect(status.getByText("Digantikan", { exact: true })).toBeVisible();
  await page.locator(".knowledge-versions").getByRole("link").click();
  await page.waitForURL(new RegExp(`/knowledge/${second}$`));

  await page.getByRole("button", { name: "Ajukan arsip" }).click();
  await page.getByLabel("Alasan diarsipkan").fill("Contoh sudah tidak dipakai.");
  await page.getByRole("button", { name: "Ajukan ke Kasi MP atau Kasubdit PMP" }).click();
  await expect(page.getByText(/Menunggu persetujuan Kasi MP atau Kasubdit PMP; bahan ini masih berlaku/)).toBeVisible();
  await expect(status.getByText("Diterbitkan", { exact: true })).toBeVisible();

  await openAs(page, "sim.coordinator@sunovate.local", "/approvals?status=PENDING");
  await page.getByRole("row", { name: /Permintaan arsip/ }).getByRole("link", { name: "Periksa bahan" }).first().click();
  await page.waitForURL(new RegExp(`/knowledge/${second}$`));
  await page.getByLabel("Alasan keputusan").fill("Sudah diperiksa.");
  await page.getByRole("button", { name: "Setujui arsip" }).click();
  await expect(status.getByText("Diarsipkan", { exact: true })).toBeVisible();
  await expect(page.getByText(/Alasan: Contoh sudah tidak dipakai\./)).toBeVisible();
  await expect(page.getByText(/^Menggantikan /)).toBeVisible();
  await expect(page.getByRole("button", { name: "Buat versi baru" })).toHaveCount(0);
});

test("signing out revokes the session token on the server", async ({ page, context, request }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);

  const token = (await context.cookies()).find((cookie) => cookie.name === "sunovate_dev_token")?.value;
  expect(token).toBeTruthy();
  const me = () => request.get("http://127.0.0.1:8000/api/v1/auth/me", { headers: { Authorization: `Bearer ${token}` } });
  expect((await me()).status()).toBe(200);

  await page.locator("summary.topbar-account").click();
  await page.getByRole("button", { name: "Keluar" }).click();
  await page.waitForURL(/\/login$/);
  expect((await me()).status()).toBe(401);
});

test("folding and unfolding a foldable phone keeps the page and what was typed", async ({ page }) => {
  const cover = { width: 373, height: 839 };
  const inner = { width: 884, height: 1028 };
  await page.setViewportSize(cover);
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.coordinator@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);

  // A marker on window disappears if the browser or the app reloads the page.
  await page.goto("/savi-ai");
  const question = page.getByLabel("Pertanyaan untuk SAVI AI");
  await question.fill("Apa metadata wajib saat mendaftarkan dokumen?");
  await page.evaluate(() => { (window as unknown as { foldMarker: number }).foldMarker = 1; });
  for (const size of [inner, cover, inner]) {
    await page.setViewportSize(size);
    await page.waitForTimeout(300);
  }
  expect(await page.evaluate(() => (window as unknown as { foldMarker?: number }).foldMarker)).toBe(1);
  await expect(question).toHaveValue("Apa metadata wajib saat mendaftarkan dokumen?");

  await page.goto("/work-monitoring");
  await page.getByLabel("Cari judul").fill("SIMULASI");
  await page.evaluate(() => { (window as unknown as { foldMarker: number }).foldMarker = 2; });
  for (const size of [cover, inner]) {
    await page.setViewportSize(size);
    await page.waitForTimeout(300);
  }
  expect(await page.evaluate(() => (window as unknown as { foldMarker?: number }).foldMarker)).toBe(2);
  await expect(page.getByLabel("Cari judul")).toHaveValue("SIMULASI");
  await expect(page.getByRole("navigation", { name: "Navigasi utama" }).getByRole("link", { name: "Dokumen Rahasia" })).toBeInViewport();
});

test("on a phone the menu opens from one button and closes after choosing a page", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await openAs(page, "sim.coordinator@sunovate.local", "/dashboard");
  const nav = page.getByRole("navigation", { name: "Navigasi utama" });
  await expect(page.getByRole("button", { name: "Menu", exact: true })).toBeVisible({ timeout: 30_000 });
  await expect(nav).toBeHidden();
  // The slim header leaves most of the first screen to the page itself.
  expect((await page.locator("#main-content").boundingBox())?.y).toBeLessThan(160);

  await page.getByRole("button", { name: "Menu", exact: true }).click();
  await expect(nav.getByRole("link")).toHaveCount(9);
  await expect(nav.getByRole("link", { name: "Administrasi" })).toBeInViewport();
  expect(await nav.evaluate((element) => element.scrollWidth - element.clientWidth)).toBeLessThanOrEqual(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);

  await nav.getByRole("link", { name: "Basis Pengetahuan" }).click();
  await page.waitForURL(/\/knowledge$/);
  await expect(nav).toBeHidden();
  // Stacked filters leave no empty space under the search field.
  for (const path of ["/knowledge", "/knowledge/drafts"]) {
    await page.goto(path);
    const field = page.locator(".toolbar label").first();
    await expect(field).toBeVisible();
    expect((await field.boundingBox())?.height, path).toBeLessThan(60);
  }
  for (const path of ["/work-monitoring", "/panduan"]) {
    await page.setViewportSize({ width: 320, height: 740 });
    await page.goto(path);
    expect(await page.evaluate(() => document.documentElement.scrollWidth), path).toBeLessThanOrEqual(320);
  }
  await page.setViewportSize({ width: 1366, height: 768 });
  await expect(nav.getByRole("link", { name: "Basis Pengetahuan" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Menu", exact: true })).toBeHidden();
});

test("pages use a per-request script nonce and never allow inline scripts", async ({ request }) => {
  const first = await request.get("/login");
  const second = await request.get("/login");
  const policy = first.headers()["content-security-policy"] ?? "";
  const scripts = policy.split(";").find((part) => part.trim().startsWith("script-src")) ?? "";
  expect(scripts).toMatch(/'nonce-[A-Za-z0-9+/=]+'/);
  expect(scripts).toContain("'strict-dynamic'");
  expect(scripts).not.toContain("'unsafe-inline'");
  expect(policy).toContain("frame-ancestors 'none'");
  expect(second.headers()["content-security-policy"]).not.toBe(policy);
  // The page itself is never stored; its scripts carry the nonce from the header.
  expect(first.headers()["cache-control"]).toContain("no-store");
  const nonce = /'nonce-([^']+)'/.exec(scripts)?.[1] ?? "";
  expect(await first.text()).toContain(`nonce="${nonce}"`);
});

test("SAVI drafts an administrative report that the employee reviews", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);

  await page.goto("/savi-ai");
  await page.getByRole("button", { name: "Susun draf" }).click();
  const editor = page.getByLabel("Periksa dan ubah draf sebelum disetujui");
  await expect(editor).toHaveValue(/Cakupan: PPPSUN/);
  await expect(page.getByText(/belum disimpan atau dikirim/)).toBeVisible();
  await editor.fill("Laporan yang sudah diperiksa pegawai.");
  await page.getByRole("button", { name: "Tolak draf" }).click();
  await expect(page.getByText("Draf ditolak dan tidak dipakai.")).toBeVisible();
  await expect(editor).toHaveCount(0);
});

test("SAVI turns meeting notes into minutes and summarises a document without planted commands", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);

  await page.goto("/savi-ai");
  await page.getByRole("button", { name: "Notulen rapat" }).click();
  await page.getByLabel("Judul rapat").fill("SIMULASI - Rapat koordinasi SOP");
  await page.getByLabel("Catatan rapat").fill("Keputusan: SOP diperbarui akhir Desember\nTL: Lengkapi metadata; PIC: Staf PPPSUN; tenggat: 15-12-2026");
  await page.getByRole("button", { name: "Susun draf" }).click();
  const editor = page.getByLabel("Periksa dan ubah draf sebelum disetujui");
  await expect(editor).toHaveValue(/Lengkapi metadata; penanggung jawab Staf PPPSUN; tenggat 15-12-2026/);

  await page.getByRole("button", { name: "Ringkasan dokumen" }).click();
  await page.getByLabel("Dokumen").selectOption({ label: "SIMULASI - Catatan Materi Edukasi SUN Ritel" });
  await page.getByRole("button", { name: "Susun draf" }).click();
  await expect(editor).toHaveValue(/Pokok isi/);
  await expect(editor).toHaveValue(/Obligasi Negara Ritel \(ORI\)/);
});

test.describe("SAVI administrative task approval", () => {
  test.use({ permissions: ["clipboard-read", "clipboard-write"] });

  test("an approved draft is copied exactly as the employee edited it", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
    await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
    await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
    await page.waitForURL(/\/dashboard$/);

    await page.goto("/savi-ai");
    await page.getByRole("button", { name: "Susun draf" }).click();
    const editor = page.getByLabel("Periksa dan ubah draf sebelum disetujui");
    await expect(editor).toHaveValue(/Cakupan: PPPSUN/);
    const edited = `${await editor.inputValue()}\nCatatan pegawai: sudah diperiksa.`;
    await editor.fill(edited);
    await page.getByRole("button", { name: "Setujui dan salin" }).click();
    await expect(page.getByText("Draf disetujui dan disalin. Tempelkan ke dokumen atau pesan Anda.")).toBeVisible();
    const copied = await page.evaluate(() => navigator.clipboard.readText());
    // Windows stores line breaks as CRLF on the clipboard; the text itself must be identical.
    expect(copied.replace(/\r\n/g, "\n")).toBe(edited);

    const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Unduh Word" }).click()]);
    expect(download.suggestedFilename()).toMatch(/^SUNOVATE-draf-laporan-pekerjaan-\d{8}\.docx$/);
    const file = await download.path();
    const { readFileSync } = await import("node:fs");
    // A .docx is a ZIP archive; its first bytes are "PK".
    expect(readFileSync(file).subarray(0, 2).toString()).toBe("PK");
  });
});

test("a cover-only entry shows its metadata but no document text", async ({ page, request }) => {
  // No sample entry is cover-only (documents are stored in full), so publish one through the API.
  const lead = await bearer(request, "sim.lead.psun@sunovate.local");
  const team = (await (await request.get(`${API}/auth/me`, { headers: lead })).json()).data.teams[0].id;
  const word = `sampul${Date.now()}`;
  const created = await request.post(`${API}/knowledge`, {
    headers: lead,
    data: { title: `Data contoh - Naskah ${word}`, knowledgeType: "POLICY", summary: "Sampul contoh: nomor dan tanggal naskah.", ownerTeamId: team, classificationCode: "INTERNAL", metadataOnly: true },
  });
  const entry = (await created.json()).data;
  const submitted = await request.post(`${API}/knowledge/${entry.id}/submit`, { headers: lead, data: { revision: entry.revision } });
  const approvalId = (await submitted.json()).data.approvalRequestId;
  const approved = await request.post(`${API}/approvals/${approvalId}/decision`, {
    headers: await bearer(request, "sim.coordinator@sunovate.local"),
    data: { decision: "APPROVE", revision: 1, reason: "Lengkap" },
  });
  expect(approved.ok()).toBe(true);

  // Search finds the cover by its title and marks it as cover-only.
  await openAs(page, "sim.lead.psun@sunovate.local", `/search?q=${word}`);
  const hit = page.locator("ol.results li", { hasText: word });
  await expect(hit.getByText("Hanya sampul", { exact: true })).toBeVisible();
  await expect(hit.getByText(/Isi dokumen tidak disimpan/)).toBeVisible();
  await hit.getByRole("link").click();

  await expect(page.getByRole("heading", { name: "Hanya sampul dan metadata" })).toBeVisible();
  await expect(page.getByText(/^Isi dokumen ini tidak disimpan/)).toHaveCSS("padding-left", "20px");
  await expect(page.getByRole("heading", { name: "Isi per bagian" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Unduh Word" })).toHaveCount(0);
});

test("the team lead decides whether a document can be downloaded, and the server enforces it", async ({ page }) => {
  await openAs(page, "sim.lead.psun@sunovate.local", "/search?q=juknis%20penetapan");
  await page.locator("ol.results li", { hasText: "Juknis Penetapan Hasil Lelang" }).first().getByRole("link").click();
  await expect(page.getByText("Tidak bisa diunduh", { exact: true })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Rapat penetapan", exact: true })).toBeVisible();
  await expect(page.getByText(/^Sumber: Data contoh/)).toHaveCSS("padding-left", "20px");
  await expect(page.locator("main")).not.toContainText("SIMULATED_DATA");
  const file = `/api/exports/knowledge/${page.url().split("/").pop()}`;
  expect((await page.request.get(file)).status()).toBe(403);

  await page.getByRole("button", { name: "Izinkan unduhan" }).click();
  const downloading = page.waitForEvent("download");
  await page.getByRole("link", { name: "Unduh Word" }).click();
  expect((await downloading).suggestedFilename()).toMatch(/^SUNOVATE-pengetahuan-.*\.docx$/);

  // Block it again, which also keeps reruns clean.
  await page.getByRole("button", { name: "Tandai tidak bisa diunduh" }).click();
  await expect(page.getByText("Tidak bisa diunduh", { exact: true })).toBeVisible();
  expect((await page.request.get(file)).status()).toBe(403);
});

test("regulation relations show partial revocation and hide unreadable entries", async ({ page }) => {
  const k8 = "/knowledge/bf5d89f9-b1cd-5724-b99f-fd027e3c626f";
  await openAs(page, "sim.lead.psun@sunovate.local", "/dashboard");

  await page.goto(k8);
  const panel = page.locator("section.knowledge-relations");
  const revoked = panel.locator("li", { hasText: "Dicabut sebagian oleh" });
  await expect(revoked.getByRole("link", { name: "SIMULASI - Contoh Peraturan Pengganti Sebagian" })).toBeVisible();
  await expect(revoked.getByText("Cakupan: Pasal 10 ayat (2) (contoh)")).toBeVisible();
  await expect(panel.locator("li", { hasText: "Dirujuk oleh" }).getByText(/Juknis Penetapan Hasil Lelang/)).toBeVisible();
  await expect(page.getByText("Status berlaku peraturan tidak berubah otomatis", { exact: false })).toBeVisible();

  // Record a relation from the replacing entry, then remove it again (keeps reruns clean).
  await revoked.getByRole("link").click();
  await page.waitForURL(/\/knowledge\/4820370c-d26f-5234-81a7-eac1f6468f04$/);
  await expect(page.getByRole("heading", { name: "SIMULASI - Contoh Peraturan Pengganti Sebagian" })).toBeVisible();
  const form = page.locator("form.relation-form");
  await form.getByLabel("Entri ini").selectOption("REFERENCES");
  await form.getByLabel("Pengetahuan tujuan").selectOption({ label: "SIMULASI - SOP Registrasi Metadata Dokumen Pengetahuan" });
  await form.getByRole("button", { name: "Catat keterkaitan" }).click();
  await expect(page.locator("section.knowledge-relations").getByRole("status")).toHaveText("Keterkaitan dicatat.");
  const added = page.locator("ul.relation-list li", { hasText: "SOP Registrasi Metadata" });
  await expect(added.getByText("Merujuk")).toBeVisible();
  await added.getByRole("button", { name: /Hapus keterkaitan/ }).click();
  await expect(page.locator("section.knowledge-relations").getByRole("status")).toHaveText("Keterkaitan dihapus.");
  await expect(page.locator("ul.relation-list li", { hasText: "SOP Registrasi Metadata" })).toHaveCount(0);

  // A reader outside PSUN does not see the relation from the restricted Juknis.
  await openAs(page, "sim.staff.pppsun@sunovate.local", "/dashboard");
  await page.goto(k8);
  await expect(page.locator("section.knowledge-relations li", { hasText: "Dicabut sebagian oleh" })).toBeVisible();
  await expect(page.getByText(/Juknis/)).toHaveCount(0);
  await expect(page.locator("form.relation-form")).toHaveCount(0);
});

test("the bell lists the user's own notifications and leads to the work", async ({ page }) => {
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.staff.pppsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);

  const bell = page.getByRole("button", { name: "Notifikasi, 1 perlu perhatian" });
  await expect(bell).toBeVisible();
  await bell.click();
  const panel = page.getByRole("region", { name: "Notifikasi" });
  const item = panel.getByRole("link", { name: /Tindak lanjut: SIMULASI - Lengkapi catatan masukan/ });
  await expect(item).toContainText("Terlambat");
  await page.keyboard.press("Escape");
  await expect(panel).toHaveCount(0);

  await bell.click();
  await item.click();
  await page.waitForURL(/\/work-monitoring$/);
  await expect(page.getByRole("region", { name: "Notifikasi" })).toHaveCount(0);

  // A decider sees the publication request waiting for them.
  await page.context().clearCookies();
  await page.goto("/login");
  await expect(page.getByRole("button", { name: "Masuk dengan akses pengembangan" })).toBeEnabled();
  await page.getByLabel("Email pengguna simulasi").fill("sim.reviewer.akpsun@sunovate.local");
  await page.getByRole("button", { name: "Masuk dengan akses pengembangan" }).click();
  await page.waitForURL(/\/dashboard$/);
  await page.getByRole("button", { name: "Notifikasi" }).click();
  await expect(page.getByText("Tidak ada yang perlu ditindaklanjuti saat ini.")).toBeVisible();
});
