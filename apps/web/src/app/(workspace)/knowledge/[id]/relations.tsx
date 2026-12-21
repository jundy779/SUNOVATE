"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import type { KnowledgeEntry, Principal } from "@sunovate/contracts";
import { RELATION_TYPE_OPTIONS, relationLabel } from "@/lib/ui-labels";

const RELATABLE = new Set(["DRAFT", "IN_REVIEW", "PUBLISHED"]);

type Option = { id: string; title: string };

/**
 * Relations to other entries (DEC-20261221-02): which regulation amends, revokes or implements
 * which. Information for readers only; it never changes an entry's status (BR-40, BR-42).
 */
export function KnowledgeRelations({
  entry,
  principal,
  options,
}: {
  entry: KnowledgeEntry;
  principal: Principal;
  options: Option[];
}) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const relations = entry.relations ?? [];
  const inTeam = principal.allTeams || principal.teams.some((team) => team.code === entry.ownerTeamCode);
  const canEdit = RELATABLE.has(entry.lifecycleStatus) && inTeam && principal.permissions.includes("knowledge:update");
  const targets = options.filter((option) => option.id !== entry.id);

  async function send(path: string, method: "POST" | "DELETE", body: unknown, done: string) {
    setBusy(true);
    setMessage(null);
    try {
      const response = await fetch("/api/knowledge-workflow", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ path, method, body }),
      });
      const result = (await response.json().catch(() => ({}))) as { message?: string };
      if (!response.ok) throw new Error(result.message ?? "Keterkaitan tidak dapat disimpan");
      setMessage(done);
      router.refresh();
      return true;
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Keterkaitan tidak dapat disimpan");
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const scope = String(form.get("scopeText") ?? "").trim();
    const saved = await send(
      `/knowledge/${entry.id}/relations`,
      "POST",
      {
        targetEntryId: String(form.get("targetEntryId") ?? ""),
        relationType: String(form.get("relationType") ?? ""),
        scopeText: scope || null,
      },
      "Keterkaitan dicatat.",
    );
    if (saved) formElement.reset();
  }

  if (!relations.length && !canEdit) return null;

  return (
    <section className="knowledge-relations" aria-labelledby="knowledge-relations-title">
      <header>
        <h2 id="knowledge-relations-title">Keterkaitan peraturan</h2>
        <p>Pengetahuan lain yang mengubah, mencabut, melaksanakan, atau merujuk entri ini.</p>
      </header>
      {relations.length ? (
        <ul className="relation-list">
          {relations.map((relation) => (
            <li key={relation.id}>
              <span className="relation-type">
                {relationLabel(relation.relationType, relation.direction, relation.scopeText)}
              </span>
              <span className="relation-target">
                <Link href={`/knowledge/${relation.entry.id}`}>{relation.entry.title}</Link>
                {relation.scopeText ? <small>Cakupan: {relation.scopeText}</small> : null}
                {relation.note ? <small>{relation.note}</small> : null}
              </span>
              {canEdit && relation.direction === "OUTGOING" ? (
                <button
                  className="button secondary"
                  type="button"
                  disabled={busy}
                  aria-label={`Hapus keterkaitan dengan ${relation.entry.title}`}
                  onClick={() =>
                    void send(`/knowledge/${entry.id}/relations/${relation.id}`, "DELETE", null, "Keterkaitan dihapus.")
                  }
                >
                  Hapus
                </button>
              ) : <span />}
            </li>
          ))}
        </ul>
      ) : (
        <p className="relation-empty">Belum ada keterkaitan yang tercatat.</p>
      )}
      {message ? <p className="workflow-feedback" role="status">{message}</p> : null}
      {canEdit && targets.length ? (
        <form className="relation-form" onSubmit={(event) => void add(event)}>
          <label>
            Entri ini
            <select name="relationType" required defaultValue="REFERENCES">
              {RELATION_TYPE_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>{option.label}</option>
              ))}
            </select>
          </label>
          <label>
            Pengetahuan tujuan
            <select name="targetEntryId" required defaultValue="">
              <option value="" disabled>Pilih pengetahuan</option>
              {targets.map((option) => (
                <option key={option.id} value={option.id}>{option.title}</option>
              ))}
            </select>
          </label>
          <label>
            Cakupan pasal (opsional)
            <input name="scopeText" maxLength={255} placeholder="mis. Pasal 10 ayat (2)" />
          </label>
          <div className="workflow-actions">
            <button className="button" disabled={busy} type="submit">Catat keterkaitan</button>
          </div>
        </form>
      ) : null}
      <p className="relation-policy">
        Keterkaitan ini informasi untuk pembaca. Status berlaku peraturan tidak berubah otomatis dan
        tetap ditetapkan pemilik konten.
      </p>
    </section>
  );
}
