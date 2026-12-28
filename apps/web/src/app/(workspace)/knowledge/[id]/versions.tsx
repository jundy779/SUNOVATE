"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { ApprovalRequest, KnowledgeEntry, KnowledgeVersionRef, Principal } from "@sunovate/contracts";
import { formatDateTime } from "@/lib/format";

const AUTHOR = ["knowledge:create", "document:create", "document:version"];

function VersionLine({ label, version }: { label: string; version: KnowledgeVersionRef }) {
  return (
    <p>
      {label} <Link href={`/knowledge/${version.id}`}>{version.title} ({version.versionLabel})</Link>
    </p>
  );
}

/**
 * Corrections and withdrawal (DEC-20261228-01). A published entry is never edited in place: a new
 * version replaces it after two approvals. Archiving takes it out of search and SAVI AI, also after
 * two approvals: the team lead asks, the Kasi MP or the Kasubdit PMP decides (DEC-20261228-05).
 */
export function KnowledgeVersions({ entry, principal, archiveRequest }: {
  entry: KnowledgeEntry;
  principal: Principal;
  archiveRequest: ApprovalRequest | null;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [archiving, setArchiving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const status = entry.lifecycleStatus;
  const { replaces, supersededBy, inProgress } = entry.versions ?? {};
  const has = (permission: string) => principal.permissions.includes(permission);
  const ownTeam = principal.teams.some((team) => team.code === entry.ownerTeamCode);
  const inTeam = principal.allTeams || ownTeam;
  const canStart = status === "PUBLISHED" && !inProgress && inTeam && AUTHOR.every(has);
  const isLead = has("knowledge:endorse") && ownTeam;
  const ownDraft = status === "DRAFT" && entry.ownerUserId === principal.id;
  const published = status === "PUBLISHED";
  const pending = published && archiveRequest?.status === "PENDING" ? archiveRequest : null;
  const refused = published && archiveRequest?.status === "REJECTED" ? archiveRequest : null;
  const canArchive =
    inTeam &&
    has("knowledge:update") &&
    ((published && isLead && !pending) || (status === "DRAFT" && (isLead || has("knowledge:archive") || ownDraft)));

  if (!canStart && !canArchive && !pending && !replaces && !supersededBy && !inProgress && status !== "ARCHIVED" && status !== "SUPERSEDED") return null;

  async function send(path: string, body: unknown, failure: string) {
    setBusy(true);
    setMessage(null);
    try {
      const response = await fetch("/api/knowledge-workflow", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path, method: "POST", body }),
      });
      const result = (await response.json().catch(() => ({}))) as { message?: string; data?: { id: string } };
      if (!response.ok) throw new Error(result.message ?? failure);
      return result.data ?? null;
    } catch (error) {
      setMessage(error instanceof Error ? error.message : failure);
      return null;
    } finally {
      setBusy(false);
    }
  }

  async function start() {
    const draft = await send(`/knowledge/${entry.id}/new-version`, {}, "Versi baru tidak dapat dibuat");
    if (draft) router.push(`/knowledge/${draft.id}`);
  }

  async function archive(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const reason = String(new FormData(event.currentTarget).get("reason") ?? "").trim();
    const done = await send(`/knowledge/${entry.id}/archive`, { revision: entry.revision, reason }, "Pengetahuan tidak dapat diarsipkan");
    if (done) {
      setArchiving(false);
      if (published) setMessage("Arsip diajukan. Berikutnya menunggu Kasi MP atau Kasubdit PMP.");
      router.refresh();
    }
  }

  async function decide(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!pending) return;
    const reason = String(new FormData(event.currentTarget).get("reason") ?? "").trim();
    const submitter = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    const body = { decision: submitter?.value, revision: pending.revision, reason };
    if (await send(`/approvals/${pending.id}/decision`, body, "Keputusan tidak dapat disimpan")) router.refresh();
  }

  return (
    <section className="knowledge-versions" aria-labelledby="knowledge-versions-title">
      <div className="knowledge-versions-main">
        <div>
          <h2 id="knowledge-versions-title">Versi dan arsip</h2>
          {status === "ARCHIVED" ? (
            <p>
              Diarsipkan{entry.archivedByName ? ` oleh ${entry.archivedByName}` : ""}
              {entry.archivedAt ? `, ${formatDateTime(entry.archivedAt)}` : ""}. Alasan: {entry.archiveReason ?? "-"}
            </p>
          ) : null}
          {status === "ARCHIVED" && archiveRequest?.status === "APPROVED" ? (
            <p>Diajukan {archiveRequest.leadApprovedByName ?? "ketua tim"}, lalu disetujui {archiveRequest.decidedByName ?? "Kasi MP atau Kasubdit PMP"}.</p>
          ) : null}
          {pending ? (
            <p>
              Diajukan untuk diarsipkan oleh {pending.leadApprovedByName ?? "ketua tim"}, {formatDateTime(pending.createdAt)}. Alasan: {pending.leadApprovalReason ?? "-"}
              {" "}{pending.canApprove ? null : "Menunggu persetujuan Kasi MP atau Kasubdit PMP; bahan ini masih berlaku."}
            </p>
          ) : null}
          {refused ? <p>Pengajuan arsip terakhir tidak disetujui{refused.decidedByName ? ` ${refused.decidedByName}` : ""}. Alasan: {refused.decisionReason ?? "-"}</p> : null}
          {status === "SUPERSEDED" ? <p>Versi ini sudah digantikan dan disimpan sebagai riwayat.</p> : null}
          {supersededBy ? <VersionLine label="Digantikan oleh" version={supersededBy} /> : null}
          {replaces ? <VersionLine label={entry.publishedAt ? "Menggantikan" : "Disusun untuk menggantikan"} version={replaces} /> : null}
          {inProgress ? <VersionLine label="Versi baru sedang disusun:" version={inProgress} /> : null}
          {canStart ? <p>Bila isinya perlu diperbaiki, buat versi baru. Versi ini tetap tampil sampai versi baru disetujui.</p> : null}
          {message ? <p role="status"><strong>{message}</strong></p> : null}
        </div>
        {canStart || canArchive ? (
          <div className="workflow-actions">
            {canArchive ? (
              <button className="button secondary" type="button" disabled={busy} aria-expanded={archiving} onClick={() => setArchiving((value) => !value)}>
                {archiving ? "Batal" : published ? "Ajukan arsip" : "Arsipkan"}
              </button>
            ) : null}
            {canStart ? <button className="button" type="button" disabled={busy} onClick={() => void start()}>Buat versi baru</button> : null}
          </div>
        ) : null}
      </div>
      {archiving && canArchive ? (
        <form className="workflow-decision" onSubmit={(event) => void archive(event)}>
          <label>Alasan diarsipkan<textarea name="reason" minLength={3} maxLength={1000} required placeholder="Misalnya: aturannya sudah tidak berlaku" /></label>
          <div>
            <p>
              {published
                ? "Bahan ini tetap berlaku sampai Kasi MP atau Kasubdit PMP menyetujui. Setelah itu bahan hilang dari pencarian dan jawaban SAVI AI."
                : "Draf ini tidak dapat diajukan lagi."}
              {" "}Riwayatnya tetap tersimpan dan arsip tidak dapat dibatalkan.
            </p>
            <div className="workflow-actions"><button className="button" type="submit" disabled={busy}>{busy ? "Menyimpan…" : published ? "Ajukan ke Kasi MP atau Kasubdit PMP" : "Ya, arsipkan"}</button></div>
          </div>
        </form>
      ) : null}
      {pending?.canApprove ? (
        <form className="workflow-decision" onSubmit={(event) => void decide(event)}>
          <label>Alasan keputusan<textarea name="reason" minLength={3} maxLength={1000} required placeholder="Tuliskan dasar keputusan secara jelas" /></label>
          <div>
            <p>Bila disetujui, bahan ini hilang dari pencarian dan jawaban SAVI AI. Arsip tidak dapat dibatalkan.</p>
            <div className="workflow-actions">
              <button className="button secondary" type="submit" name="decision" value="REJECT" disabled={busy}>Tolak arsip</button>
              <button className="button" type="submit" name="decision" value="APPROVE" disabled={busy}>Setujui arsip</button>
            </div>
          </div>
        </form>
      ) : null}
    </section>
  );
}
