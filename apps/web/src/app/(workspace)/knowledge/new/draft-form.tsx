"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import { classificationLabel, KNOWLEDGE_TYPE_OPTIONS } from "@/lib/ui-labels";
import { newSection, SectionFields, sectionPayload } from "../section-fields";

export interface TeamOption {
  id: string;
  code: string;
  name: string;
}

export function DraftForm({ teams, classifications }: { teams: TeamOption[]; classifications: readonly string[] }) {
  const router = useRouter();
  const [sections, setSections] = useState(() => [newSection()]);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  if (!teams.length) return <p className="workflow-waiting">Akun Anda belum terdaftar di tim mana pun. Hubungi pengelola pengetahuan.</p>;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const value = (name: string) => String(form.get(name) ?? "").trim();
    setBusy(true);
    setMessage(null);
    try {
      const response = await fetch("/api/knowledge-workflow", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          path: "/knowledge",
          method: "POST",
          body: {
            title: value("title"),
            knowledgeType: value("knowledgeType"),
            summary: value("summary"),
            ownerTeamId: value("ownerTeamId"),
            classificationCode: value("classificationCode"),
            sharingScope: value("sharingScope"),
            sections: sectionPayload(sections),
          },
        }),
      });
      const result = (await response.json().catch(() => ({}))) as { message?: string; data?: { id: string } };
      if (!response.ok || !result.data) throw new Error(result.message ?? "Draf tidak dapat disimpan");
      // Stay busy while the new page opens, so that a second click cannot create a second draft.
      router.push(`/knowledge/${result.data.id}`);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Draf tidak dapat disimpan");
      setBusy(false);
    }
  }

  return (
    <form className="draft-form" onSubmit={(event) => void save(event)}>
      <div className="draft-form-fields">
        <label className="workflow-wide">Judul<input name="title" minLength={5} maxLength={255} required /></label>
        <label className="workflow-wide">Ringkasan<textarea name="summary" minLength={10} maxLength={2000} rows={3} required placeholder="Satu atau dua kalimat tentang isi bahan ini" /></label>
        <label>Jenis pengetahuan<select name="knowledgeType" defaultValue="SOP">{KNOWLEDGE_TYPE_OPTIONS.map(([code, label]) => <option key={code} value={code}>{label}</option>)}</select></label>
        <label>Tim pemilik<select name="ownerTeamId">{teams.map((team) => <option key={team.id} value={team.id}>{team.code} · {team.name}</option>)}</select></label>
        <label>Klasifikasi<select name="classificationCode" defaultValue={classifications.includes("INTERNAL") ? "INTERNAL" : classifications[0]}>{classifications.map((code) => <option key={code} value={code}>{classificationLabel(code)}</option>)}</select></label>
        <label>Jangkauan setelah terbit<select name="sharingScope" defaultValue="TEAM"><option value="TEAM">Tim pemilik</option><option value="DIRECTORATE">Direktorat</option></select></label>
      </div>
      <h2>Isi per bagian</h2>
      <SectionFields sections={sections} onChange={setSections} />
      {message ? <p className="workflow-feedback draft-form-error" role="alert">{message}</p> : null}
      <div className="workflow-actions"><button className="button" type="submit" disabled={busy}>{busy ? "Menyimpan…" : "Simpan draf"}</button></div>
    </form>
  );
}
