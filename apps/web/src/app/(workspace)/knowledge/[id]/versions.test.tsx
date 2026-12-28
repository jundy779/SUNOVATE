import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { ApprovalRequest, KnowledgeEntry, Principal } from "@sunovate/contracts";
import { SectionEditor } from "./section-editor";
import { KnowledgeVersions } from "./versions";

const refresh = vi.fn();
const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, push }) }));

const NONE = { replaces: null, supersededBy: null, inProgress: null };
const ENTRY = {
  id: "00000000-0000-4000-8000-000000000101",
  title: "SIMULASI - Juknis contoh",
  knowledgeType: "POLICY",
  summary: "Ringkasan contoh.",
  lifecycleStatus: "PUBLISHED",
  sharingScope: "TEAM",
  classificationCode: "RESTRICTED",
  ownerTeamCode: "PSUN",
  ownerUserId: "00000000-0000-4000-8000-000000000001",
  versionLabel: "v1.0",
  revision: 4,
  updatedAt: "2026-10-15T00:00:00Z",
  dataOrigin: "SIMULATED_DATA",
  downloadAllowed: true,
  versions: NONE,
  sections: [{ index: 0, sectionLabel: "Tujuan", content: "Isi lama." }],
} satisfies KnowledgeEntry;

const OWNER = {
  id: "00000000-0000-4000-8000-000000000001",
  email: "owner@example.test",
  displayName: "Pemilik",
  roles: ["knowledge_owner"],
  permissions: ["knowledge:read", "knowledge:create", "knowledge:update", "document:create", "document:version"],
  teams: [{ id: "t1", code: "PSUN" }],
  allTeams: false,
  clearanceCode: "RESTRICTED",
} satisfies Principal;
const LEAD = { ...OWNER, permissions: [...OWNER.permissions, "knowledge:endorse"] };
const READER = { ...OWNER, permissions: ["knowledge:read"] };

const reply = (body: unknown = {}) => vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(body), { status: 200 }));
const sent = (mock: ReturnType<typeof reply>) => JSON.parse(String((mock.mock.calls[0]?.[1] as RequestInit).body));

afterEach(() => { vi.restoreAllMocks(); refresh.mockReset(); push.mockReset(); });

describe("KnowledgeVersions", () => {
  it("membuka draf versi baru setelah dibuat", async () => {
    const mock = reply({ data: { id: "baru" } });
    render(<KnowledgeVersions entry={ENTRY} principal={OWNER} archiveRequest={null} />);
    expect(screen.queryByRole("button", { name: "Arsipkan" })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Buat versi baru" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/knowledge/baru"));
    expect(sent(mock).path).toBe(`/knowledge/${ENTRY.id}/new-version`);
  });

  it("tidak menawarkan versi baru saat satu versi sedang disusun, dan tidak tampil bagi pembaca", () => {
    const inProgress = { id: "draf", title: "Juknis contoh", versionLabel: "v2.0", lifecycleStatus: "DRAFT" as const };
    const view = render(<KnowledgeVersions entry={{ ...ENTRY, versions: { ...NONE, inProgress } }} principal={LEAD} archiveRequest={null} />);
    expect(screen.queryByRole("button", { name: "Buat versi baru" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Juknis contoh (v2.0)" })).toHaveAttribute("href", "/knowledge/draf");
    view.rerender(<KnowledgeVersions entry={ENTRY} principal={READER} archiveRequest={null} />);
    expect(view.container).toBeEmptyDOMElement();
  });

  it("mengajukan arsip dengan alasan, bukan langsung mengarsipkan", async () => {
    const mock = reply({ data: { id: ENTRY.id } });
    render(<KnowledgeVersions entry={ENTRY} principal={LEAD} archiveRequest={null} />);
    fireEvent.click(screen.getByRole("button", { name: "Ajukan arsip" }));
    expect(mock).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Alasan diarsipkan"), { target: { value: "Aturannya sudah diganti." } });
    fireEvent.click(screen.getByRole("button", { name: "Ajukan ke Kasi MP atau Kasubdit PMP" }));
    await waitFor(() => expect(refresh).toHaveBeenCalledOnce());
    expect(sent(mock).body).toEqual({ revision: 4, reason: "Aturannya sudah diganti." });
    expect(screen.getByRole("status")).toHaveTextContent("Arsip diajukan");
  });

  it("memberi tombol keputusan hanya kepada pemberi persetujuan kedua", async () => {
    const request = {
      id: "arsip", requestType: "KNOWLEDGE_ARCHIVE", status: "PENDING", revision: 1, canApprove: false, createdAt: "2026-12-28T00:00:00Z",
      leadApprovedByName: "Ketua Tim", leadApprovalReason: "Aturannya sudah diganti.",
    } as ApprovalRequest;
    const view = render(<KnowledgeVersions entry={ENTRY} principal={LEAD} archiveRequest={request} />);
    expect(screen.getByText(/Menunggu persetujuan Kasi MP atau Kasubdit PMP/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /arsip/i })).not.toBeInTheDocument();

    const mock = reply({ data: { id: "arsip" } });
    view.rerender(<KnowledgeVersions entry={ENTRY} principal={READER} archiveRequest={{ ...request, canApprove: true }} />);
    fireEvent.change(screen.getByLabelText("Alasan keputusan"), { target: { value: "Sudah benar." } });
    fireEvent.click(screen.getByRole("button", { name: "Setujui arsip" }));
    await waitFor(() => expect(refresh).toHaveBeenCalledOnce());
    expect(sent(mock)).toEqual({ path: "/approvals/arsip/decision", method: "POST", body: { decision: "APPROVE", revision: 1, reason: "Sudah benar." } });
  });

  it("menyebut versi yang pernah terbit sebagai pengganti, juga setelah diarsipkan", () => {
    const replaces = { id: "lama", title: "Juknis contoh", versionLabel: "v1.0", lifecycleStatus: "SUPERSEDED" as const };
    const archived = { ...ENTRY, lifecycleStatus: "ARCHIVED" as const, versions: { ...NONE, replaces } };
    const view = render(<KnowledgeVersions entry={{ ...archived, publishedAt: "2026-12-28T00:00:00Z" }} principal={LEAD} archiveRequest={null} />);
    expect(screen.getByText(/^Menggantikan/)).toBeInTheDocument();
    view.rerender(<KnowledgeVersions entry={{ ...archived, publishedAt: null }} principal={LEAD} archiveRequest={null} />);
    expect(screen.getByText(/^Disusun untuk menggantikan/)).toBeInTheDocument();
  });

  it("menampilkan alasan arsip tanpa tombol", () => {
    render(<KnowledgeVersions entry={{ ...ENTRY, lifecycleStatus: "ARCHIVED", archiveReason: "Sudah diganti.", archivedByName: "Ketua Tim" }} principal={LEAD} archiveRequest={null} />);
    expect(screen.getByText(/Diarsipkan oleh Ketua Tim.*Sudah diganti\./)).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

describe("SectionEditor", () => {
  it("menyimpan isi draf yang diubah beserta bagian baru", async () => {
    const mock = reply();
    const view = render(<SectionEditor entry={ENTRY} principal={OWNER} />);
    expect(view.container).toBeEmptyDOMElement(); // published text is never edited in place
    view.rerender(<SectionEditor entry={{ ...ENTRY, lifecycleStatus: "DRAFT" }} principal={OWNER} />);
    fireEvent.click(screen.getByRole("button", { name: "Ubah isi" }));
    fireEvent.change(screen.getByLabelText("Isi"), { target: { value: "Isi baru." } });
    fireEvent.click(screen.getByRole("button", { name: "Tambah bagian" }));
    fireEvent.change(screen.getAllByLabelText("Judul bagian")[1]!, { target: { value: "Lampiran" } });
    fireEvent.change(screen.getAllByLabelText("Isi")[1]!, { target: { value: "Isi lampiran." } });
    fireEvent.click(screen.getByRole("button", { name: "Simpan isi" }));
    await waitFor(() => expect(refresh).toHaveBeenCalledOnce());
    expect(sent(mock)).toEqual({
      path: `/knowledge/${ENTRY.id}/sections`,
      method: "PUT",
      body: { revision: 4, sections: [{ sectionLabel: "Tujuan", content: "Isi baru." }, { sectionLabel: "Lampiran", content: "Isi lampiran." }] },
    });
  });
});
