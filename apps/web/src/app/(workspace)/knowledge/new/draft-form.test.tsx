import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DraftForm } from "./draft-form";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }) }));

const TEAMS = [{ id: "t1", code: "PPPSUN", name: "Tim contoh" }];
const type = (label: string, value: string) => fireEvent.change(screen.getByLabelText(label), { target: { value } });

function fill() {
  type("Judul", "Data contoh - Panduan baru");
  type("Ringkasan", "Ringkasan contoh.");
  type("Judul bagian", "Tujuan");
  type("Isi", "Isi contoh.");
}

afterEach(() => { vi.restoreAllMocks(); push.mockReset(); });

describe("DraftForm", () => {
  it("menyimpan draf beserta isinya lalu membuka halamannya", async () => {
    const mock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ data: { id: "draf" } }), { status: 200 }));
    render(<DraftForm teams={TEAMS} classifications={["PUBLIC", "INTERNAL"]} />);
    expect(screen.queryByRole("option", { name: "Terbatas" })).not.toBeInTheDocument();
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Simpan draf" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/knowledge/draf"));
    expect(screen.getByRole("button", { name: "Menyimpan…" })).toBeDisabled();
    expect(JSON.parse(String((mock.mock.calls[0]?.[1] as RequestInit).body))).toEqual({
      path: "/knowledge",
      method: "POST",
      body: {
        title: "Data contoh - Panduan baru",
        knowledgeType: "SOP",
        summary: "Ringkasan contoh.",
        ownerTeamId: "t1",
        classificationCode: "INTERNAL",
        sharingScope: "TEAM",
        sections: [{ sectionLabel: "Tujuan", content: "Isi contoh." }],
      },
    });
  });

  it("menampilkan alasan penolakan dan mempertahankan isian", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ message: "Isi bahan memerlukan pemeriksaan" }), { status: 422 }));
    render(<DraftForm teams={TEAMS} classifications={["INTERNAL"]} />);
    fill();
    fireEvent.click(screen.getByRole("button", { name: "Simpan draf" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Isi bahan memerlukan pemeriksaan");
    expect(screen.getByLabelText("Isi")).toHaveValue("Isi contoh.");
    expect(screen.getByRole("button", { name: "Simpan draf" })).toBeEnabled();
    expect(push).not.toHaveBeenCalled();
  });
});
