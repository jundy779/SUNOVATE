import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SaviAdminTask } from "./savi-admin-task";

const DRAFT = {
  draftId: "11111111-1111-4111-8111-111111111111",
  kind: "WORK_REPORT",
  title: "Draf laporan pekerjaan",
  text: "Draf laporan pekerjaan per 11-11-2026\nCakupan: PPPSUN",
  sources: [{ type: "TASK", id: "t1", title: "SIMULASI - Tugas" }],
};

function mockFetch() {
  const calls: { url: string; body?: unknown }[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      const data = url.endsWith("work-report") ? DRAFT : { decision: "REJECTED" };
      return new Response(JSON.stringify({ data }), { status: 201 });
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

describe("SaviAdminTask", () => {
  it("shows the draft for review and never saves it before the employee decides", async () => {
    const calls = mockFetch();
    render(<SaviAdminTask />);
    fireEvent.click(screen.getByRole("button", { name: "Susun draf" }));
    const editor = await screen.findByLabelText("Periksa dan ubah draf sebelum disetujui");
    expect((editor as HTMLTextAreaElement).value).toContain("Cakupan: PPPSUN");
    expect(screen.getByText(/belum disimpan atau dikirim/)).toBeInTheDocument();
    expect(calls.map((call) => call.url)).toEqual(["/api/savi/tasks/work-report"]);
  });

  it("records an edited rejection without sending the text", async () => {
    const calls = mockFetch();
    render(<SaviAdminTask />);
    fireEvent.click(screen.getByRole("button", { name: "Susun draf" }));
    const editor = await screen.findByLabelText("Periksa dan ubah draf sebelum disetujui");
    fireEvent.change(editor, { target: { value: "Teks yang diubah pegawai" } });
    fireEvent.click(screen.getByRole("button", { name: "Tolak draf" }));
    await waitFor(() => expect(screen.getByText("Draf ditolak dan tidak dipakai.")).toBeInTheDocument());
    const review = calls.find((call) => call.url === "/api/savi/tasks/reviews")?.body as Record<string, unknown>;
    expect(review).toEqual({ draftId: DRAFT.draftId, kind: "WORK_REPORT", decision: "REJECTED", edited: true });
    expect(JSON.stringify(review)).not.toContain("Teks yang diubah");
  });
});

describe("SaviAdminTask, tasks from the mentor directive", () => {
  function mockDraft(kind: string, text: string, sources: unknown[] = []) {
    const calls: { url: string; body?: unknown }[] = [];
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string, init?: RequestInit) => {
        calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
        return new Response(JSON.stringify({ data: { ...DRAFT, kind, text, sources } }), { status: 201 });
      }),
    );
    return calls;
  }

  it("turns typed meeting notes into a draft and sends only the filled fields", async () => {
    const calls = mockDraft("MEETING_NOTES", "Draf notulen rapat: Koordinasi SOP");
    render(<SaviAdminTask />);
    fireEvent.click(screen.getByRole("button", { name: "Notulen rapat" }));
    expect(screen.getByRole("button", { name: "Notulen rapat" })).toHaveAttribute("aria-pressed", "true");
    fireEvent.change(screen.getByLabelText("Judul rapat"), { target: { value: "Koordinasi SOP" } });
    fireEvent.change(screen.getByLabelText("Tanggal rapat"), { target: { value: "2026-12-07" } });
    fireEvent.change(screen.getByLabelText("Catatan rapat"), {
      target: { value: "Keputusan: SOP diperbarui\nTL: Lengkapi metadata; PIC: Staf" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Susun draf" }));
    const editor = await screen.findByLabelText("Periksa dan ubah draf sebelum disetujui");
    expect((editor as HTMLTextAreaElement).value).toContain("Koordinasi SOP");
    expect(screen.getByText(/Disusun dari isian Anda/)).toBeInTheDocument();
    expect(calls[0]).toEqual({
      url: "/api/savi/tasks/meeting-notes",
      body: {
        title: "Koordinasi SOP",
        meetingDate: "2026-12-07",
        notes: "Keputusan: SOP diperbarui\nTL: Lengkapi metadata; PIC: Staf",
      },
    });
  });

  it("summarises only a document from the readable list", async () => {
    const doc = { type: "KNOWLEDGE", id: "22222222-2222-4222-8222-222222222222", title: "SIMULASI - SOP" };
    const calls = mockDraft("DOCUMENT_SUMMARY", "Draf ringkasan dokumen: SIMULASI - SOP", [doc]);
    render(<SaviAdminTask documents={[{ id: doc.id, title: doc.title, published: true }]} />);
    fireEvent.click(screen.getByRole("button", { name: "Ringkasan dokumen" }));
    expect(screen.getByLabelText("Dokumen")).toHaveValue(doc.id);
    fireEvent.click(screen.getByRole("button", { name: "Susun draf" }));
    await screen.findByLabelText("Periksa dan ubah draf sebelum disetujui");
    expect(screen.getByText(/Disusun dari dokumen “SIMULASI - SOP”/)).toBeInTheDocument();
    expect(calls[0]).toEqual({ url: "/api/savi/tasks/document-summary", body: { knowledgeId: doc.id } });
  });

  it("explains when there is no readable document to summarise", () => {
    render(<SaviAdminTask documents={[]} />);
    fireEvent.click(screen.getByRole("button", { name: "Ringkasan dokumen" }));
    expect(screen.getByText("Belum ada dokumen yang boleh Anda baca untuk diringkas.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Susun draf" })).toBeDisabled();
  });
});
