import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ChunkPreviewWorkbench } from "./workbench";

afterEach(() => vi.restoreAllMocks());

describe("ChunkPreviewWorkbench", () => {
  it("menampilkan hasil pemeriksaan tanpa tindakan simpan", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({
      data: {
        documentLabel: "SIMULASI - Bahan",
        knowledgeType: "REGULATION",
        chunkCount: 2,
        totalWords: 12,
        persisted: false,
        chunks: [
          { index: 0, sectionLabel: "Pasal 1", content: "Isi ketentuan pertama.", wordCount: 3, contentHash: "abcdef1234567890" },
          { index: 1, sectionLabel: "Pasal 2", content: "Isi ketentuan kedua.", wordCount: 3, contentHash: "123456abcdef7890" },
        ],
      },
      meta: { dataLabel: "SIMULATED_DATA" },
    }), { status: 200, headers: { "Content-Type": "application/json" } }));

    render(<ChunkPreviewWorkbench teams={[]} canSave={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Periksa pembagian" }));

    await waitFor(() => expect(screen.getByText("Pasal 1")).toBeInTheDocument());
    expect(screen.getByText("Pasal 2")).toBeInTheDocument();
    expect(screen.getByText("Tidak")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /simpan|terbit/i })).not.toBeInTheDocument();
  });

  it("menampilkan pesan kegagalan dari layanan", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(
      JSON.stringify({ message: "Bahan tidak dapat diperiksa" }),
      { status: 422, headers: { "Content-Type": "application/json" } },
    ));
    render(<ChunkPreviewWorkbench teams={[]} canSave={false} />);
    fireEvent.click(screen.getByRole("button", { name: "Periksa pembagian" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Bahan tidak dapat diperiksa");
  });

  it("membaca berkas simulasi lalu menampilkan hasil ekstraksi", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({
      data: {
        documentLabel: "SIMULASI - Bahan pemeriksaan dokumen SUN", knowledgeType: "REGULATION",
        extractedText: "Pasal 1\nIsi hasil pembacaan berkas simulasi.", chunkCount: 1, totalWords: 6,
        persisted: false, extraction: { format: "TXT", sizeBytes: 48,
          checksum: "abcdef1234567890", pageCount: null, paragraphCount: null, sheetCount: null,
          status: "EXTRACTED", nextStep: "HUMAN_REVIEW", statusHistory: ["PENDING", "EXTRACTED"], persisted: false },
        chunks: [{ index: 0, sectionLabel: "Pasal 1", content: "Pasal 1\nIsi hasil pembacaan berkas simulasi.",
          wordCount: 6, contentHash: "abcdef1234567890" }],
      }, meta: { dataLabel: "SIMULATED_DATA" },
    }), { status: 200, headers: { "Content-Type": "application/json" } }));

    render(<ChunkPreviewWorkbench teams={[]} canSave={false} />);
    const file = new File(["Pasal 1\nIsi hasil pembacaan berkas simulasi."], "SIMULASI-contoh.txt", { type: "text/plain" });
    fireEvent.change(screen.getByLabelText("Berkas simulasi"), { target: { files: [file] } });

    expect(await screen.findByText(/Berkas TXT berhasil dibaca/)).toBeInTheDocument();
    expect(screen.getByText("Menunggu pemeriksaan manusia")).toBeInTheDocument();
    expect(screen.getByLabelText("Teks hasil pembacaan dokumen")).toHaveValue(
      "Pasal 1\nIsi hasil pembacaan berkas simulasi.",
    );
    expect(fetchMock).toHaveBeenCalledWith("/api/knowledge/extract-preview", expect.objectContaining({
      method: "POST", body: expect.any(FormData),
    }));
  });

  function previewWithOrigin(fileOrigin: Record<string, unknown>) {
    return new Response(JSON.stringify({
      data: {
        documentLabel: "SIMULASI - Hasil pindaian", knowledgeType: "OTHER",
        extractedText: "Isi hasil pembacaan berkas simulasi.", chunkCount: 1, totalWords: 5,
        persisted: false, extraction: { format: "PDF", sizeBytes: 900,
          checksum: "abcdef1234567890", pageCount: 1, paragraphCount: null, sheetCount: null,
          status: "EXTRACTED", nextStep: "HUMAN_REVIEW", statusHistory: ["PENDING", "EXTRACTED"],
          persisted: false, fileOrigin },
        chunks: [{ index: 0, sectionLabel: "Bagian 1", content: "Isi hasil pembacaan berkas simulasi.",
          wordCount: 5, contentHash: "abcdef1234567890" }],
      }, meta: { dataLabel: "SIMULATED_DATA" },
    }), { status: 200, headers: { "Content-Type": "application/json" } });
  }

  it("memperingatkan pemeriksa tentang jejak aplikasi pihak ketiga", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(previewWithOrigin({
      status: "THIRD_PARTY", application: "iLovePDF / CamScanner", madeWithOffice: false,
      thirdPartyTools: ["iLovePDF", "CamScanner"], watermarks: ["Scanned with CamScanner"],
      externalDomains: ["ilovepdf.com", "jdih.kemenkeu.go.id"], vendorDomains: ["ilovepdf.com"],
      needsAttention: true,
    }));

    render(<ChunkPreviewWorkbench teams={[]} canSave={false} />);
    const file = new File(["%PDF"], "SIMULASI-pindaian.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("Berkas simulasi"), { target: { files: [file] } });

    const panel = await screen.findByRole("region", { name: "Asal berkas" });
    expect(panel).toHaveTextContent("iLovePDF / CamScanner");
    expect(screen.getByRole("note")).toHaveTextContent("Jejak aplikasi pihak ketiga: iLovePDF, CamScanner");
    expect(screen.getByRole("note")).toHaveTextContent("Teks tanda air: “Scanned with CamScanner”");
    expect(screen.getByRole("note")).toHaveTextContent("Tautan ke situs aplikasi pihak ketiga: ilovepdf.com");
    expect(panel).toHaveTextContent("Tautan ke luar: jdih.kemenkeu.go.id");
  });

  it("tidak memberi peringatan untuk berkas Office tanpa jejak pihak ketiga", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(previewWithOrigin({
      status: "OFFICE", application: "Microsoft Office Word", madeWithOffice: true, thirdPartyTools: [],
      watermarks: [], externalDomains: [], vendorDomains: [], needsAttention: false,
    }));

    render(<ChunkPreviewWorkbench teams={[]} canSave={false} />);
    const file = new File(["isi"], "SIMULASI-word.docx", { type: "application/vnd.openxmlformats-officedocument.wordprocessingml.document" });
    fireEvent.change(screen.getByLabelText("Berkas simulasi"), { target: { files: [file] } });

    const panel = await screen.findByRole("region", { name: "Asal berkas" });
    expect(panel).toHaveTextContent("Microsoft Office Word");
    expect(panel).toHaveTextContent("Tidak ditemukan jejak aplikasi pihak ketiga yang dikenal.");
    expect(screen.queryByRole("note")).not.toBeInTheDocument();
  });

  it("memperingatkan bila pembuat tidak tercatat atau bukan Microsoft Office", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(previewWithOrigin({
      status: "UNKNOWN", application: null, madeWithOffice: false, thirdPartyTools: [],
      watermarks: [], externalDomains: [], vendorDomains: [], needsAttention: true,
    }));
    render(<ChunkPreviewWorkbench teams={[]} canSave={false} />);
    fireEvent.change(screen.getByLabelText("Berkas simulasi"), { target: { files: [new File(["%PDF"], "SIMULASI-a.pdf", { type: "application/pdf" })] } });
    expect(await screen.findByRole("note")).toHaveTextContent("Aplikasi pembuat tidak tercatat.");
    expect(screen.getByRole("region", { name: "Asal berkas" })).toHaveTextContent("Tidak tercatat di berkas");
  });

  it("menyebut aplikasi selain Microsoft Office", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(previewWithOrigin({
      status: "OTHER_APPLICATION", application: "Adobe Acrobat Pro (64-bit) 24.1", madeWithOffice: false,
      thirdPartyTools: [], watermarks: [], externalDomains: [], vendorDomains: [], needsAttention: true,
    }));
    render(<ChunkPreviewWorkbench teams={[]} canSave={false} />);
    fireEvent.change(screen.getByLabelText("Berkas simulasi"), { target: { files: [new File(["%PDF"], "SIMULASI-b.pdf", { type: "application/pdf" })] } });
    expect(await screen.findByRole("note")).toHaveTextContent("Dibuat dengan aplikasi selain Microsoft Office: Adobe Acrobat Pro (64-bit) 24.1");
  });

  it("menjelaskan bahwa berkas yang ditolak tidak disimpan", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response(JSON.stringify({
      code: "UNSAFE_SIMULATED_FILE", message: "Berkas mengandung isi yang tidak diizinkan",
      details: { extractionStatus: "QUARANTINED", reasonCode: "BINARY_CONTENT", persisted: false },
    }), { status: 422, headers: { "Content-Type": "application/json" } }));

    render(<ChunkPreviewWorkbench teams={[]} canSave={false} />);
    const file = new File(["isi"], "SIMULASI-ditolak.txt", { type: "text/plain" });
    fireEvent.change(screen.getByLabelText("Berkas simulasi"), { target: { files: [file] } });

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Berkas mengandung isi yang tidak diizinkan. Berkas tidak disimpan.",
    );
    expect(screen.queryByText("Menunggu pemeriksaan manusia")).not.toBeInTheDocument();
  });

  it("menyimpan hasil yang sudah diperiksa sebagai draf", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch");
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({
      data: { documentLabel: "SIMULASI - Bahan", knowledgeType: "REGULATION", chunkCount: 1,
        totalWords: 3, persisted: false, chunks: [{ index: 0, sectionLabel: "Pasal 1",
          content: "Isi ketentuan pertama.", wordCount: 3, contentHash: "abcdef1234567890" }] },
      meta: { dataLabel: "SIMULATED_DATA" },
    }), { status: 200, headers: { "Content-Type": "application/json" } }));
    fetchMock.mockResolvedValueOnce(new Response(JSON.stringify({
      data: { id: "00000000-0000-4000-8000-000000000099", title: "SIMULASI - Bahan" },
      meta: { dataLabel: "SIMULATED_DATA" },
    }), { status: 201, headers: { "Content-Type": "application/json" } }));

    render(<ChunkPreviewWorkbench teams={[{ id: "team-1", code: "PSUN", name: "Peraturan SUN" }]} canSave />);
    fireEvent.click(screen.getByRole("button", { name: "Periksa pembagian" }));
    await screen.findByText("Pasal 1");
    fireEvent.click(screen.getByRole("button", { name: "Setujui pembagian dan simpan draf" }));

    expect(await screen.findByText("Draf berhasil disimpan.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Buka draf" })).toHaveAttribute(
      "href", "/knowledge/00000000-0000-4000-8000-000000000099",
    );
    expect(fetchMock).toHaveBeenLastCalledWith("/api/knowledge/chunk-drafts", expect.any(Object));
  });
});
