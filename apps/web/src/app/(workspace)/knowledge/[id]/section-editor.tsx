"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import type { KnowledgeEntry, Principal } from "@sunovate/contracts";
import { newSection, SectionFields, sectionPayload, type DraftSection } from "../section-fields";

const REQUIRED = ["knowledge:update", "document:create"];

/** Lets the author of a draft change its text, section by section (DEC-20261228-01). */
export function SectionEditor({ entry, principal }: { entry: KnowledgeEntry; principal: Principal }) {
  const router = useRouter();
  const [sections, setSections] = useState<DraftSection[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const canEdit =
    entry.lifecycleStatus === "DRAFT" &&
    !entry.metadataOnly &&
    entry.ownerUserId === principal.id &&
    REQUIRED.every((permission) => principal.permissions.includes(permission));
  if (!canEdit) return null;

  function open() {
    const current = (entry.sections ?? []).map((s) => newSection(s.sectionLabel, s.content));
    setMessage(null);
    setSections(current.length ? current : [newSection()]);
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
          body: { revision: entry.revision, sections: sectionPayload(sections) },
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
          <SectionFields sections={sections} onChange={setSections} />
          <div className="workflow-actions">
            <button className="button" type="submit" disabled={busy}>{busy ? "Menyimpan…" : "Simpan isi"}</button>
          </div>
        </form>
      ) : null}
    </div>
  );
}
