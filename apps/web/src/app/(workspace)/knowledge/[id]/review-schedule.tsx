"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import type { KnowledgeEntry, Principal } from "@sunovate/contracts";
import { ReviewTag } from "@/components/page-elements";
import { formatDate } from "@/lib/format";

const REVIEWABLE = new Set(["DRAFT", "IN_REVIEW", "PUBLISHED"]);

/** Periodic review date of an entry (meeting 6 Oct 2026); owners schedule or confirm a review. */
export function ReviewSchedule({ entry, principal }: { entry: KnowledgeEntry; principal: Principal }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const inTeam = principal.allTeams || principal.teams.some((team) => team.code === entry.ownerTeamCode);
  const canSchedule = REVIEWABLE.has(entry.lifecycleStatus) && inTeam && principal.permissions.includes("knowledge:update");
  if (!REVIEWABLE.has(entry.lifecycleStatus)) return null;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const submitter = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement | null;
    const reviewed = submitter?.value === "reviewed";
    setBusy(true); setMessage(null);
    try {
      const response = await fetch("/api/knowledge-workflow", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          path: `/knowledge/${entry.id}/review-schedule`,
          method: "POST",
          body: { revision: entry.revision, nextReviewDate: String(form.get("nextReviewDate") ?? ""), reviewed },
        }),
      });
      const result = (await response.json().catch(() => ({}))) as { message?: string };
      if (!response.ok) throw new Error(result.message ?? "Jadwal tidak dapat disimpan");
      setMessage(reviewed ? "Tinjau ulang dicatat selesai dan jadwal berikutnya disimpan." : "Jadwal tinjau ulang disimpan.");
      router.refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Jadwal tidak dapat disimpan");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="review-schedule" aria-labelledby="review-schedule-title">
      <header>
        <h2 id="review-schedule-title">Tinjau ulang berkala</h2>
        <p>Pengetahuan yang sudah tervalidasi ditinjau kembali agar yang usang diperbarui atau diarsipkan.</p>
      </header>
      <p className="review-schedule-now">
        <span>Jadwal berikutnya: <strong>{formatDate(entry.nextReviewDate)}</strong></span>
        <ReviewTag state={entry.reviewState} />
      </p>
      {message ? <p className="workflow-feedback" role="status">{message}</p> : null}
      {canSchedule ? (
        <form className="review-schedule-form" onSubmit={(event) => void save(event)}>
          <label>
            Tanggal tinjau ulang berikutnya
            <input type="date" name="nextReviewDate" required defaultValue={entry.nextReviewDate ?? ""} aria-describedby="review-schedule-hint" />
          </label>
          <p id="review-schedule-hint" className="muted">Pilih tanggal setelah hari ini. Isi dan klasifikasi tidak berubah.</p>
          <div className="workflow-actions">
            <button className="button secondary" disabled={busy} type="submit" name="action" value="schedule">Simpan jadwal</button>
            <button className="button" disabled={busy} type="submit" name="action" value="reviewed">Tandai sudah ditinjau</button>
          </div>
        </form>
      ) : null}
    </section>
  );
}
