"use client";

import { useRef, useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import type { KnowledgeEntry, Principal } from "@sunovate/contracts";

const REQUIRED = ["knowledge:update", "document:create", "document:version"];

type Section = { key: number; sectionLabel: string; content: string };

/** Lets the author of a draft change its text, section by section (DEC-20261228-01). */
export function SectionEditor({ entry, principal }: { entry: KnowledgeEntry; principal: Principal }) {
  const router = useRouter();
  const nextKey = useRef(0);
  const [sections, setSections] = useState<Section[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const canEdit =
    entry.lifecycleStatus === "DRAFT" &&
    !entry.metadataOnly &&
    entry.ownerUserId === principal.id &&
    REQUIRED.every((permission) => principal.permissions.includes(permission));
  if (!canEdit) return null;

  const blank = (): Section => ({ key: nextKey.current++, sectionLabel: "", content: "" });

  function open() {
    const current = (entry.sections ?? []).map((s) => ({ key: nextKey.current++, sectionLabel: s.sectionLabel, content: s.content }));
    setMessage(null);
    setSections(current.length ? current : [blank()]);
  }

  function change(key: number, field: "sectionLabel" | "content", value: string) {
    setSections((items) => items?.map((item) => (item.key === key ? { ...item, [field]: value } : item)) ?? null);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!sections) return;
    setBusy(true);
    setMessage(null);
    try {
      const response = await fetch("/api/knowledge-workflow", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          path: `/knowledge/${entry.id}/sections`,
          method: "PUT",
          body: { revision: entry.revision, sections: sections.map(({ sectionLabel, content }) => ({ sectionLabel, content })) },
        }),
      });
      const result = (await response.json().catch(() => ({}))) as { message?: string };
      if (!response.ok) throw new Error(result.message ?? "Isi tidak dapat disimpan");
      setSections(null);
      setMessage("Isi draf disimpan.");
      router.refresh();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Isi tidak dapat disimpan");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="section-editor">
      <div className="workflow-actions">
        <button className="button secondary" type="button" disabled={busy} onClick={() => (sections ? setSections(null) : open())}>
          {sections ? "Batal ubah isi" : "Ubah isi"}
        </button>
      </div>
      {message ? <p className="workflow-feedback" role="status">{message}</p> : null}
      {sections ? (
        <form onSubmit={(event) => void save(event)}>
          {sections.map((section, index) => (
            <fieldset key={section.key}>
              <legend>Bagian {index + 1}</legend>
              <label>Judul bagian<input value={section.sectionLabel} maxLength={255} required onChange={(event) => change(section.key, "sectionLabel", event.target.value)} /></label>
              <label>Isi<textarea value={section.content} maxLength={8000} required onChange={(event) => change(section.key, "content", event.target.value)} /></label>
              {sections.length > 1 ? (
                <button className="button secondary" type="button" aria-label={`Hapus bagian ${index + 1}`} onClick={() => setSections(sections.filter((item) => item.key !== section.key))}>
                  Hapus bagian
                </button>
              ) : null}
            </fieldset>
          ))}
          <div className="workflow-actions">
            <button className="button secondary" type="button" disabled={sections.length >= 80} onClick={() => setSections([...sections, blank()])}>Tambah bagian</button>
            <button className="button" type="submit" disabled={busy}>{busy ? "Menyimpan…" : "Simpan isi"}</button>
          </div>
        </form>
      ) : null}
    </div>
  );
}
