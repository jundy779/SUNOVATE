"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import type { KnowledgeEntry, Principal } from "@sunovate/contracts";
import { NoDownloadTag } from "@/components/page-elements";

const SETTABLE = new Set(["DRAFT", "IN_REVIEW", "PUBLISHED"]);

/** Word download of an entry, and the marker with which the owner team's lead blocks it. */
export function DownloadPolicy({ entry, principal }: { entry: KnowledgeEntry; principal: Principal }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const isLead = principal.permissions.includes("knowledge:endorse") && principal.teams.some((team) => team.code === entry.ownerTeamCode);
  const canSet = SETTABLE.has(entry.lifecycleStatus) && (isLead || principal.permissions.includes("knowledge:publish"));
  if (entry.metadataOnly) return null;

  async function toggle() {
    const downloadAllowed = !entry.downloadAllowed;
    setBusy(true); setMessage(null);
    try {
      const response = await fetch("/api/knowledge-workflow", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          path: `/knowledge/${entry.id}/download-policy`,
          method: "POST",
          body: { revision: entry.revision, downloadAllowed },
        }),
      });
      const result = (await response.json().catch(() => ({}))) as { message?: string };
      if (!response.ok) throw new Error(result.message ?? "Aturan unduhan tidak dapat disimpan");
      setMessage(downloadAllowed ? "Dokumen kini dapat diunduh." : "Dokumen kini tidak bisa diunduh.");
      router.refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Aturan unduhan tidak dapat disimpan");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="download-policy" aria-labelledby="download-policy-title">
      <div>
        <h2 id="download-policy-title">Unduhan dokumen {entry.downloadAllowed ? null : <NoDownloadTag />}</h2>
        <p>
          {!entry.downloadAllowed
            ? "Atas usulan ketua tim pemilik, isi hanya dapat dibaca di SUNOVATE. SAVI AI tetap dapat memakainya untuk menjawab pembaca yang berhak."
            : entry.lifecycleStatus === "PUBLISHED"
              ? "Pembaca yang berhak dapat mengunduh isi sebagai berkas Word. Setiap unduhan dicatat."
              : "Isi dapat diunduh sebagai berkas Word setelah terbit."}
        </p>
        {message ? <p role="status"><strong>{message}</strong></p> : null}
      </div>
      <div className="workflow-actions">
        {canSet ? (
          <button className="button secondary" type="button" disabled={busy} onClick={() => void toggle()}>
            {entry.downloadAllowed ? "Tandai tidak bisa diunduh" : "Izinkan unduhan"}
          </button>
        ) : null}
        {entry.downloadAllowed && entry.lifecycleStatus === "PUBLISHED" ? (
          <a className="button" href={`/api/exports/knowledge/${entry.id}`} download>Unduh Word</a>
        ) : null}
      </div>
    </section>
  );
}
