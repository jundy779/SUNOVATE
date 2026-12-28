import type { Metadata } from "next";
import Link from "next/link";
import type { ApprovalRequest, Principal } from "@sunovate/contracts";
import { ClassificationTag, EmptyState, PageHeader, StatusTag } from "@/components/page-elements";
import { apiGet } from "@/lib/api";
import { formatDateTime } from "@/lib/format";

export const metadata: Metadata = { title: "Antrean Pemeriksaan" };

type SearchParams = Promise<{ status?: string; teamCode?: string }>;

const STATUS_LABELS: Record<string, string> = {
  PENDING: "Menunggu keputusan",
  APPROVED: "Disetujui",
  REJECTED: "Dikembalikan",
  CANCELLED: "Dibatalkan",
};

const REQUEST_LABELS: Record<string, string> = {
  KNOWLEDGE_PUBLICATION: "Pemeriksaan sebelum penerbitan",
  KNOWLEDGE_ARCHIVE: "Permintaan arsip",
};

/** The two approvals of a publication or an archive request: which step it is at and who it waits for. */
const STAGES = {
  TEAM_LEAD: { step: "Tahap 1 dari 2", waitsFor: "Menunggu ketua tim" },
  KNOWLEDGE_MANAGEMENT: { step: "Tahap 2 dari 2", waitsFor: "Menunggu Kasi MP atau Kasubdit PMP" },
};

function tone(status: string) {
  if (status === "APPROVED") return "success" as const;
  if (status === "REJECTED" || status === "CANCELLED") return "risk" as const;
  return "warning" as const;
}

export default async function ApprovalsPage({ searchParams }: { searchParams: SearchParams }) {
  const { status = "", teamCode = "" } = await searchParams;
  const [{ data: principal }, { data: teams }] = await Promise.all([
    apiGet<Principal>("/auth/me"),
    apiGet<{ id: string; code: string; name: string }[]>("/teams"),
  ]);
  const params = new URLSearchParams({ pageSize: "100" });
  for (const requestType of Object.keys(REQUEST_LABELS)) params.append("requestType", requestType);
  if (["PENDING", "APPROVED", "REJECTED", "CANCELLED"].includes(status)) params.set("status", status);
  if (teamCode) params.set("teamCode", teamCode);
  const { data, meta } = await apiGet<ApprovalRequest[]>(`/approvals?${params.toString()}`);
  const pending = data.filter((item) => item.status === "PENDING").length;
  const isReviewer = principal.permissions.includes("approval:decide");

  return (
    <>
      <PageHeader
        eyebrow="Tata kelola pengetahuan"
        title="Antrean pemeriksaan"
        description={isReviewer ? "Tinjau bahan yang menunggu keputusan dalam lingkup kewenangan Anda." : "Pantau status bahan yang telah Anda ajukan untuk diperiksa."}
      />
      <div className="approval-summary" aria-label="Ringkasan antrean">
        <div><strong>{meta.total ?? data.length}</strong><span>Permintaan ditampilkan</span></div>
        <div><strong>{pending}</strong><span>Menunggu keputusan</span></div>
        <div className="approval-role"><strong>{isReviewer ? "Sebagai pemeriksa" : "Sebagai pengaju"}</strong><span>Tampilan sesuai peran Anda</span></div>
      </div>
      <form className="toolbar" aria-label="Penyaringan antrean">
        <label><span className="sr-only">Status</span><select name="status" defaultValue={status}><option value="">Semua status</option>{Object.entries(STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label><span className="sr-only">Tim</span><select name="teamCode" defaultValue={teamCode}><option value="">Semua tim</option>{teams.map((team) => <option key={team.id} value={team.code}>{team.code} · {team.name}</option>)}</select></label>
        <button className="button" type="submit">Terapkan</button>
        {(status || teamCode) ? <Link className="button secondary" href="/approvals">Bersihkan</Link> : null}
      </form>
      {data.length ? (
        <div className="table-wrap panel approval-table"><table><thead><tr><th>Bahan pengetahuan</th><th>Pengaju</th><th>Tim</th><th>Status</th><th>Klasifikasi</th><th>Diajukan</th><th>Tindak lanjut</th></tr></thead>
          <tbody>{data.map((item) => <tr key={item.id}>
            <td><strong>{item.targetTitle ?? "Bahan tidak tersedia"}</strong><small>{REQUEST_LABELS[item.requestType] ?? "Permintaan tindakan"}</small></td>
            <td>{item.requestedByName ?? "Pengguna tidak tersedia"}{item.requestedBy === principal.id ? <small>Pengajuan saya</small> : null}</td>
            <td>{item.ownerTeamCode ?? "-"}</td>
            <td><StatusTag tone={tone(item.status)}>{item.stage ? STAGES[item.stage].step : STATUS_LABELS[item.status] ?? "Status belum dikenal"}</StatusTag>{item.stage ? <small>{STAGES[item.stage].waitsFor}</small> : null}</td>
            <td><ClassificationTag code={item.classificationCode} /></td>
            <td>{formatDateTime(item.createdAt)}</td>
            <td>{item.targetEntityId && item.targetTitle ? <Link className="action-link" href={`/knowledge/${item.targetEntityId}`}>{item.canApprove ? "Periksa bahan" : "Buka detail"}</Link> : "-"}</td>
          </tr>)}</tbody>
        </table></div>
      ) : <EmptyState title="Tidak ada permintaan yang cocok" description="Ubah filter atau periksa kembali setelah ada bahan yang diajukan." />}
      <p className="approval-policy-note">Bahan terbit atau diarsipkan setelah dua persetujuan: ketua tim pemilik, lalu Kasi MP atau Kasubdit PMP. Keputusan dilakukan pada detail bahan, dan pengaju tidak dapat memutuskan permintaannya sendiri.</p>
    </>
  );
}
