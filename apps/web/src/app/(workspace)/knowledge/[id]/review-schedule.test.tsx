import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { KnowledgeEntry, Principal } from "@sunovate/contracts";
import { ReviewSchedule } from "./review-schedule";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

const ENTRY = {
  id: "00000000-0000-4000-8000-000000000102",
  title: "SIMULASI - Playbook Penyusunan Close Out Note",
  knowledgeType: "PLAYBOOK",
  summary: "Ringkasan bahan simulasi untuk menguji tinjau ulang berkala.",
  lifecycleStatus: "PUBLISHED",
  sharingScope: "TEAM",
  classificationCode: "INTERNAL",
  ownerTeamCode: "PPSUN",
  ownerUserId: "00000000-0000-4000-8000-000000000001",
  versionLabel: "v1.0",
  revision: 3,
  updatedAt: "2026-10-15T00:00:00Z",
  dataOrigin: "SIMULATED_DATA",
  nextReviewDate: "2026-09-30",
  reviewState: "OVERDUE",
  downloadAllowed: true,
} satisfies KnowledgeEntry;

const OWNER = {
  id: ENTRY.ownerUserId,
  email: "owner@example.test",
  displayName: "Pemilik",
  roles: ["knowledge_owner"],
  permissions: ["knowledge:read", "knowledge:update", "document:version"],
  teams: [{ id: "t-ppsun", code: "PPSUN" }], allTeams: false, clearanceCode: "INTERNAL",
} satisfies Principal;

afterEach(() => { vi.restoreAllMocks(); refresh.mockReset(); });

describe("ReviewSchedule", () => {
  it("menandai jadwal yang terlewat dan memberi pemilik tombol tinjau", () => {
    render(<ReviewSchedule entry={ENTRY} principal={OWNER} />);
    expect(screen.getByText("Lewat jadwal tinjau")).toBeInTheDocument();
    expect(screen.getByLabelText("Tanggal tinjau ulang berikutnya")).toHaveAccessibleDescription(/setelah hari ini/);
    expect(screen.getByRole("button", { name: "Tandai sudah ditinjau" })).toBeInTheDocument();
  });

  it("hanya menampilkan jadwal kepada pembaca di luar tim pemilik", () => {
    render(<ReviewSchedule entry={ENTRY} principal={{ ...OWNER, teams: [{ id: "t-x", code: "PPPSUN" }] }} />);
    expect(screen.getByText("Lewat jadwal tinjau")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Simpan jadwal" })).not.toBeInTheDocument();
  });

  it("memberi staf biasa tombolnya hanya pada draf yang ditulisnya sendiri", () => {
    const staff = { ...OWNER, roles: ["staff"], permissions: ["knowledge:read", "knowledge:update"] };
    const button = () => screen.queryByRole("button", { name: "Tandai sudah ditinjau" });
    const view = render(<ReviewSchedule entry={ENTRY} principal={staff} />);
    expect(button()).not.toBeInTheDocument();
    view.rerender(<ReviewSchedule entry={{ ...ENTRY, lifecycleStatus: "DRAFT" }} principal={staff} />);
    expect(button()).toBeInTheDocument();
    view.rerender(<ReviewSchedule entry={{ ...ENTRY, lifecycleStatus: "DRAFT", ownerUserId: "lain" }} principal={staff} />);
    expect(button()).not.toBeInTheDocument();
  });

  it("tidak tampil untuk pengetahuan yang sudah diarsipkan", () => {
    const { container } = render(<ReviewSchedule entry={{ ...ENTRY, lifecycleStatus: "ARCHIVED" }} principal={OWNER} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("mengirim tanggal baru dan tanda selesai ditinjau", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify({ data: {} }), { status: 200 }));
    render(<ReviewSchedule entry={ENTRY} principal={OWNER} />);
    fireEvent.change(screen.getByLabelText("Tanggal tinjau ulang berikutnya"), { target: { value: "2027-04-01" } });
    fireEvent.click(screen.getByRole("button", { name: "Tandai sudah ditinjau" }));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
    const body = JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body)) as { path: string; body: unknown };
    expect(body.path).toBe(`/knowledge/${ENTRY.id}/review-schedule`);
    expect(body.body).toEqual({ revision: 3, nextReviewDate: "2027-04-01", reviewed: true });
    expect(screen.getByRole("status")).toHaveTextContent("dicatat selesai");
  });
});
