"use client";

import { useState, type FormEvent } from "react";

type TaskKind = "WORK_REPORT" | "MEETING_NOTES" | "MEMO" | "CLOSE_OUT_NOTE" | "DOCUMENT_SUMMARY";

interface Draft {
  draftId: string;
  kind: TaskKind;
  title: string;
  text: string;
  sources: { type: string; id: string; title: string }[];
}

export interface SummaryDocument {
  id: string;
  title: string;
  published: boolean;
}

type Phase = "idle" | "loading" | "review" | "saving" | "accepted" | "rejected" | "error";

interface Field {
  name: string;
  label: string;
  kind?: "text" | "date" | "textarea" | "select";
  options?: [string, string][];
  required?: boolean;
  minLength?: number;
  maxLength: number;
  hint?: string;
}

interface TaskDef {
  kind: TaskKind;
  label: string;
  path: string;
  title: string;
  intro: string;
  fields: Field[];
}

const WORK_REPORT: TaskDef = {
  kind: "WORK_REPORT",
  label: "Laporan pekerjaan",
  path: "work-report",
  title: "Draf laporan pekerjaan",
  intro:
    "SAVI menyusun rekap dari Monitoring Kerja yang boleh Anda akses: tugas aktif, yang terlambat, yang jatuh tempo dekat, dan yang selesai minggu ini. Anda memeriksa dan mengubahnya sebelum dipakai.",
  fields: [],
};

const TASKS: TaskDef[] = [
  WORK_REPORT,
  {
    kind: "MEETING_NOTES",
    label: "Notulen rapat",
    path: "meeting-notes",
    title: "Draf notulen dan tindak lanjut",
    intro:
      "Tulis catatan rapat satu poin per baris. Awali keputusan dengan “Keputusan:” dan tindak lanjut dengan “TL:”, lalu tambahkan “PIC:” dan “tenggat:” bila ada. SAVI menyusunnya menjadi notulen tanpa menambah isi.",
    fields: [
      { name: "title", label: "Judul rapat", required: true, minLength: 3, maxLength: 200 },
      { name: "meetingDate", label: "Tanggal rapat", kind: "date", required: true, maxLength: 10 },
      { name: "place", label: "Tempat", maxLength: 200 },
      { name: "participants", label: "Peserta", maxLength: 2000, hint: "Pisahkan dengan koma." },
      {
        name: "notes",
        label: "Catatan rapat",
        kind: "textarea",
        required: true,
        minLength: 10,
        maxLength: 8000,
        hint: "Contoh: TL: Lengkapi metadata SOP; PIC: Staf PPPSUN; tenggat: 15-12-2026",
      },
    ],
  },
  {
    kind: "MEMO",
    label: "Nota dinas atau surat",
    path: "memo",
    title: "Draf nota dinas atau surat",
    intro:
      "SAVI menyusun naskah dalam format umum dari poin yang Anda tulis. Nomor naskah dibiarkan kosong; sesuaikan dengan ketentuan tata naskah dinas sebelum ditandatangani.",
    fields: [
      { name: "letterType", label: "Jenis naskah", kind: "select", options: [["NOTA_DINAS", "Nota dinas"], ["SURAT", "Surat"]], required: true, maxLength: 20 },
      { name: "recipient", label: "Kepada", required: true, minLength: 3, maxLength: 300 },
      { name: "sender", label: "Dari", required: true, minLength: 3, maxLength: 300 },
      { name: "subject", label: "Hal", required: true, minLength: 3, maxLength: 300 },
      { name: "nature", label: "Sifat", kind: "select", options: [["Biasa", "Biasa"], ["Segera", "Segera"], ["Sangat Segera", "Sangat segera"]], required: true, maxLength: 20 },
      { name: "attachment", label: "Lampiran", maxLength: 200 },
      { name: "points", label: "Isi pokok", kind: "textarea", required: true, minLength: 10, maxLength: 6000, hint: "Satu poin per baris." },
    ],
  },
  {
    kind: "CLOSE_OUT_NOTE",
    label: "Close out note",
    path: "close-out-note",
    title: "Draf close out note",
    intro:
      "Catatan penutup satu lembar setelah kegiatan atau transaksi selesai. Tulis satu butir per baris; tiap bagian dibatasi lima butir agar muat satu lembar. Format ini usulan sampai format baku ditetapkan.",
    fields: [
      { name: "activity", label: "Nama kegiatan", required: true, minLength: 3, maxLength: 200 },
      { name: "period", label: "Periode", required: true, minLength: 3, maxLength: 100, hint: "Contoh: Oktober sampai Desember 2026" },
      { name: "result", label: "Ringkasan hasil", kind: "textarea", required: true, minLength: 10, maxLength: 1500 },
      { name: "wentWell", label: "Yang berjalan baik", kind: "textarea", maxLength: 2000 },
      { name: "obstacles", label: "Kendala", kind: "textarea", maxLength: 2000 },
      { name: "lessons", label: "Pelajaran", kind: "textarea", required: true, minLength: 5, maxLength: 2000 },
      { name: "recommendations", label: "Rekomendasi untuk kegiatan berikutnya", kind: "textarea", maxLength: 2000 },
    ],
  },
  {
    kind: "DOCUMENT_SUMMARY",
    label: "Ringkasan dokumen",
    path: "document-summary",
    title: "Draf ringkasan dokumen",
    intro:
      "Pilih dokumen di Basis Pengetahuan yang boleh Anda baca. SAVI merangkum identitas, ringkasan, dan pokok isi tiap bagian, hanya dari isi dokumen itu.",
    fields: [{ name: "knowledgeId", label: "Dokumen", kind: "select", required: true, maxLength: 36 }],
  },
];

function today(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

function initialValues(task: TaskDef, documents: SummaryDocument[]): Record<string, string> {
  const values: Record<string, string> = {};
  for (const field of task.fields) values[field.name] = field.options?.[0]?.[0] ?? "";
  if (task.kind === "MEETING_NOTES") values.meetingDate = today();
  if (task.kind === "DOCUMENT_SUMMARY") values.knowledgeId = documents[0]?.id ?? "";
  return values;
}

function sourceNote(draft: Draft): string {
  if (draft.kind === "WORK_REPORT") return `Disusun dari ${draft.sources.length} butir Monitoring Kerja.`;
  if (draft.kind === "DOCUMENT_SUMMARY") return `Disusun dari dokumen “${draft.sources[0]?.title ?? "terpilih"}”.`;
  return "Disusun dari isian Anda, tanpa tambahan isi dari SAVI.";
}

/**
 * SAVI administrative tasks (DEC-20261111-02): SAVI drafts, the employee reviews.
 * Nothing is saved or sent automatically; accepting copies the reviewed text for the employee.
 */
export function SaviAdminTask({ documents = [] }: { documents?: SummaryDocument[] }) {
  const [task, setTask] = useState<TaskDef>(WORK_REPORT);
  const [values, setValues] = useState<Record<string, string>>(() => initialValues(WORK_REPORT, documents));
  const [phase, setPhase] = useState<Phase>("idle");
  const [draft, setDraft] = useState<Draft | null>(null);
  const [text, setText] = useState("");
  const [message, setMessage] = useState("");
  const [downloading, setDownloading] = useState(false);

  function choose(next: TaskDef) {
    setTask(next);
    setValues(initialValues(next, documents));
    setDraft(null);
    setText("");
    setMessage("");
    setPhase("idle");
  }

  async function generate(event?: FormEvent) {
    event?.preventDefault();
    setPhase("loading");
    setMessage("");
    try {
      const payload: Record<string, string> = {};
      for (const field of task.fields) {
        const value = values[field.name]?.trim() ?? "";
        if (value) payload[field.name] = value;
      }
      const response = await fetch(`/api/savi/tasks/${task.path}`, {
        method: "POST",
        ...(task.fields.length
          ? { headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }
          : {}),
      });
      if (!response.ok) {
        setPhase("error");
        setMessage(
          response.status === 404
            ? "Dokumen tidak ditemukan atau tidak boleh Anda baca."
            : response.status === 422
              ? "Isian belum lengkap atau terlalu panjang. Periksa kembali."
              : "Draf belum dapat disusun. Coba lagi beberapa saat lagi.",
        );
        return;
      }
      const body = (await response.json()) as { data: Draft };
      setDraft(body.data);
      setText(body.data.text);
      setPhase("review");
    } catch {
      setPhase("error");
      setMessage("Draf belum dapat disusun. Coba lagi beberapa saat lagi.");
    }
  }

  async function decide(decision: "ACCEPTED" | "REJECTED") {
    if (!draft) return;
    setPhase("saving");
    try {
      const response = await fetch("/api/savi/tasks/reviews", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draftId: draft.draftId, kind: draft.kind, decision, edited: text !== draft.text }),
      });
      if (!response.ok) throw new Error();
      if (decision === "ACCEPTED") {
        try {
          await navigator.clipboard.writeText(text);
          setMessage("Draf disetujui dan disalin. Tempelkan ke dokumen atau pesan Anda.");
        } catch {
          setMessage("Draf disetujui. Salin teks di atas secara manual.");
        }
        setPhase("accepted");
      } else {
        setMessage("Draf ditolak dan tidak dipakai.");
        setDraft(null);
        setPhase("rejected");
      }
    } catch {
      setPhase("review");
      setMessage("Keputusan belum tercatat. Coba lagi.");
    }
  }

  async function downloadWord() {
    if (!draft) return;
    setDownloading(true);
    try {
      const response = await fetch("/api/savi/tasks/documents/word", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ draftId: draft.draftId, kind: draft.kind, text }),
      });
      if (!response.ok) throw new Error();
      const disposition = response.headers.get("content-disposition") ?? "";
      const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? "SUNOVATE-draf.docx";
      const url = URL.createObjectURL(await response.blob());
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setMessage("Berkas Word belum dapat dibuat. Teks yang disetujui tetap dapat disalin.");
    } finally {
      setDownloading(false);
    }
  }

  const busy = phase === "loading" || phase === "saving";
  const noDocuments = task.kind === "DOCUMENT_SUMMARY" && documents.length === 0;
  const submitLabel = phase === "loading" ? "Menyusun draf…" : draft ? "Susun ulang" : "Susun draf";

  return (
    <div className="savi-task">
      <div className="savi-task-picker" role="group" aria-label="Pilih tugas administratif">
        {TASKS.map((item) => (
          <button
            key={item.kind}
            type="button"
            className="savi-task-choice"
            aria-pressed={item.kind === task.kind}
            onClick={() => choose(item)}
            disabled={busy}
          >
            {item.label}
          </button>
        ))}
      </div>
      <form className="savi-task-form" onSubmit={generate}>
        <div className="savi-task-intro">
          <div>
            <h3>{task.title}</h3>
            <p>{task.intro}</p>
          </div>
          {task.fields.length === 0 ? (
            <button className="button" type="submit" disabled={busy}>
              {submitLabel}
            </button>
          ) : null}
        </div>
        {task.fields.length ? (
          <div className="savi-task-fields">
            {task.fields.map((field) => {
              const id = `savi-${task.kind}-${field.name}`;
              const common = {
                id,
                name: field.name,
                value: values[field.name] ?? "",
                required: field.required,
                maxLength: field.maxLength,
                disabled: busy,
              };
              const onChange = (value: string) => setValues((old) => ({ ...old, [field.name]: value }));
              const hintId = field.hint ? `${id}-hint` : undefined;
              return (
                <div key={field.name} className={field.kind === "textarea" ? "savi-task-field savi-task-wide" : "savi-task-field"}>
                  <label htmlFor={id}>{field.label}</label>
                  {field.kind === "textarea" ? (
                    <textarea {...common} aria-describedby={hintId} minLength={field.minLength} rows={field.name === "notes" || field.name === "points" ? 7 : 3} onChange={(event) => onChange(event.target.value)} />
                  ) : field.kind === "select" ? (
                    <select {...common} aria-describedby={hintId} onChange={(event) => onChange(event.target.value)}>
                      {field.name === "knowledgeId"
                        ? documents.map((doc) => (
                            <option key={doc.id} value={doc.id}>
                              {doc.title}
                              {doc.published ? "" : " (draf)"}
                            </option>
                          ))
                        : field.options?.map(([value, label]) => (
                            <option key={value} value={value}>
                              {label}
                            </option>
                          ))}
                    </select>
                  ) : (
                    <input {...common} aria-describedby={hintId} type={field.kind === "date" ? "date" : "text"} minLength={field.minLength} onChange={(event) => onChange(event.target.value)} />
                  )}
                  {field.hint ? <small id={hintId}>{field.hint}</small> : null}
                </div>
              );
            })}
            <div className="savi-task-wide">
              {noDocuments ? <p className="notice">Belum ada dokumen yang boleh Anda baca untuk diringkas.</p> : null}
              <button className="button" type="submit" disabled={busy || noDocuments}>
                {submitLabel}
              </button>
            </div>
          </div>
        ) : null}
      </form>
      {draft && phase !== "rejected" ? (
        <div className="savi-task-review">
          <label htmlFor="savi-task-text">Periksa dan ubah draf sebelum disetujui</label>
          <textarea id="savi-task-text" value={text} onChange={(event) => setText(event.target.value)} rows={14} />
          <p className="savi-task-sources">{sourceNote(draft)} Draf belum disimpan atau dikirim ke mana pun.</p>
          <div className="savi-task-actions">
            <button className="button" type="button" onClick={() => decide("ACCEPTED")} disabled={phase !== "review"}>
              Setujui dan salin
            </button>
            {phase === "accepted" ? (
              <button className="button button-secondary" type="button" onClick={downloadWord} disabled={downloading}>
                {downloading ? "Membuat berkas…" : "Unduh Word"}
              </button>
            ) : null}
            <button className="button button-secondary" type="button" onClick={() => decide("REJECTED")} disabled={phase !== "review"}>
              Tolak draf
            </button>
          </div>
        </div>
      ) : null}
      {message ? <p className={phase === "error" ? "notice notice-error" : "notice"} role="status">{message}</p> : null}
    </div>
  );
}
