"use client";

export interface DraftSection {
  key: number;
  sectionLabel: string;
  content: string;
}

const MAX_SECTIONS = 80;
let nextKey = 0;

export const newSection = (sectionLabel = "", content = ""): DraftSection => ({ key: nextKey++, sectionLabel, content });

export const sectionPayload = (sections: DraftSection[]) =>
  sections.map(({ sectionLabel, content }) => ({ sectionLabel, content }));

/** Title and text of each section of a draft, with buttons to add and remove sections. */
export function SectionFields({ sections, onChange }: { sections: DraftSection[]; onChange: (sections: DraftSection[]) => void }) {
  const change = (key: number, field: "sectionLabel" | "content", value: string) =>
    onChange(sections.map((item) => (item.key === key ? { ...item, [field]: value } : item)));

  return (
    <div className="section-fields">
      {sections.map((section, index) => (
        <fieldset key={section.key}>
          <legend>Bagian {index + 1}</legend>
          <label>Judul bagian<input value={section.sectionLabel} maxLength={255} required onChange={(event) => change(section.key, "sectionLabel", event.target.value)} /></label>
          <label>Isi<textarea value={section.content} maxLength={8000} required onChange={(event) => change(section.key, "content", event.target.value)} /></label>
          {sections.length > 1 ? (
            <button className="button secondary" type="button" aria-label={`Hapus bagian ${index + 1}`} onClick={() => onChange(sections.filter((item) => item.key !== section.key))}>
              Hapus bagian
            </button>
          ) : null}
        </fieldset>
      ))}
      <button className="button secondary section-add" type="button" disabled={sections.length >= MAX_SECTIONS} onClick={() => onChange([...sections, newSection()])}>Tambah bagian</button>
    </div>
  );
}
