import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import type { KnowledgeEntry, Principal } from "@sunovate/contracts";
import { KNOWLEDGE_STATUSES } from "@sunovate/shared-types";
import {
  ClassificationTag,
  CoverOnlyTag,
  EmptyState,
  PageHeader,
  ReviewTag,
  SimulatedLabel,
  StatusTag,
  TablePagination,
  pageFromParam,
} from "@/components/page-elements";
import { apiGet } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import { knowledgeStatusLabel, knowledgeTypeLabel } from "@/lib/ui-labels";

export const metadata: Metadata = { title: "Basis Pengetahuan" };

type SearchParams = Promise<{ q?: string; status?: string; tinjau?: string; halaman?: string }>;

const PAGE_SIZE = 10;

export default async function KnowledgePage({ searchParams }: { searchParams: SearchParams }) {
  const { q = "", status: rawStatus = "", tinjau: rawReview = "", halaman } = await searchParams;
  const status = (KNOWLEDGE_STATUSES as readonly string[]).includes(rawStatus) ? rawStatus : "";
  const tinjau = rawReview === "perlu" ? "perlu" : "";
  const page = pageFromParam(halaman);
  const params = new URLSearchParams({ page: String(page), pageSize: String(PAGE_SIZE) });
  if (q) params.set("q", q);
  if (status) params.set("status", status);
  if (tinjau) params.set("review", "ATTENTION");
  const [{ data, meta }, { data: me }] = await Promise.all([
    apiGet<KnowledgeEntry[]>(`/knowledge?${params.toString()}`),
    apiGet<Principal>("/auth/me"),
  ]);

  const canReview = me.permissions.includes("knowledge:review");
  const canWrite = me.permissions.includes("knowledge:create") && me.permissions.includes("document:create");
  const total = meta.total ?? data.length;
  const lastPage = Math.max(1, Math.ceil(total / PAGE_SIZE));
  if (page > lastPage) {
    // A page number past the end (an old link or a typed URL) goes to the last page instead.
    const back = new URLSearchParams(Object.entries({ q, status, tinjau }).filter(([, value]) => value));
    if (lastPage > 1) back.set("halaman", String(lastPage));
    redirect(back.size ? `/knowledge?${back.toString()}` : "/knowledge");
  }

  return (
    <>
      <PageHeader
        eyebrow="Basis Pengetahuan"
        title="Pengetahuan institusional"
        description="Informasi dan ringkasan pengetahuan yang boleh Anda akses. Berkas resmi tetap berada pada tempat penyimpanan yang telah disetujui."
        action={canWrite || canReview || me.roles.includes("knowledge_owner") ? (
          <div className="page-actions">
            {canReview || me.roles.includes("knowledge_owner") ? (
              <Link className="button secondary" href="/knowledge/drafts">Cari draf</Link>
            ) : null}
            {canReview ? (
              <Link className="button secondary" href="/knowledge/ingestion-preview">Periksa isi dokumen</Link>
            ) : null}
            {canWrite ? <Link className="button" href="/knowledge/new">Tulis draf</Link> : null}
          </div>
        ) : <SimulatedLabel />}
      />
      <form className="toolbar" role="search" aria-label="Penyaringan pengetahuan">
        <label>
          <span className="sr-only">Kata kunci</span>
          <input type="search" name="q" defaultValue={q} placeholder="Cari judul atau ringkasan" />
        </label>
        <label>
          <span className="sr-only">Status</span>
          <select name="status" defaultValue={status}>
            <option value="">Semua status aktif</option>
            {KNOWLEDGE_STATUSES.map((s) => (
              <option key={s} value={s}>
                {knowledgeStatusLabel(s)}
              </option>
            ))}
          </select>
        </label>
        <label>
          <span className="sr-only">Tinjau ulang</span>
          <select name="tinjau" defaultValue={tinjau}>
            <option value="">Semua jadwal tinjau</option>
            <option value="perlu">Perlu ditinjau ulang</option>
          </select>
        </label>
        <button className="button" type="submit">
          Terapkan
        </button>
        <span className="muted">{total} entri</span>
      </form>
      {data.length ? (
        <div className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th scope="col">Judul</th>
                  <th scope="col">Jenis</th>
                  <th scope="col">Tim</th>
                  <th scope="col">Status</th>
                  <th scope="col">Klasifikasi</th>
                  <th scope="col">Diperbarui</th>
                </tr>
              </thead>
              <tbody>
                {data.map((entry) => (
                  <tr key={entry.id}>
                    <td>
                      <Link className="action-link" href={`/knowledge/${entry.id}`}>
                        {entry.title}
                      </Link>
                    </td>
                    <td>{knowledgeTypeLabel(entry.knowledgeType)}</td>
                    <td>{entry.ownerTeamCode ?? "-"}</td>
                    <td>
                      <StatusTag tone={entry.lifecycleStatus === "PUBLISHED" ? "success" : "neutral"}>
                        {knowledgeStatusLabel(entry.lifecycleStatus)}
                      </StatusTag>
                      {entry.reviewState === "OVERDUE" || entry.reviewState === "DUE_SOON" ? (
                        <> <ReviewTag state={entry.reviewState} /></>
                      ) : null}
                      {entry.metadataOnly ? <> <CoverOnlyTag /></> : null}
                    </td>
                    <td>
                      <ClassificationTag code={entry.classificationCode} />
                    </td>
                    <td>{formatDateTime(entry.updatedAt)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <TablePagination pathname="/knowledge" query={{ q, status, tinjau }} page={page} pageSize={PAGE_SIZE} total={total} />
        </div>
      ) : (
        <EmptyState
          title="Tidak ada pengetahuan yang cocok"
          description="Ubah kata kunci atau filter. Hasil hanya memuat entri dalam cakupan tim dan klasifikasi Anda."
        />
      )}
    </>
  );
}
