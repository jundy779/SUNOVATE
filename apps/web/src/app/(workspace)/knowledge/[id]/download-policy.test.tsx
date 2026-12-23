import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { KnowledgeEntry, Principal } from "@sunovate/contracts";
import { DownloadPolicy } from "./download-policy";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));

const ENTRY = {
  id: "00000000-0000-4000-8000-000000000101",
  title: "SIMULASI - Juknis contoh",
  knowledgeType: "POLICY",
  summary: "Ringkasan contoh.",
  lifecycleStatus: "PUBLISHED",
  sharingScope: "TEAM",
  classificationCode: "RESTRICTED",
  ownerTeamCode: "PSUN",
  ownerUserId: null,
  versionLabel: "v1.0",
  revision: 4,
  updatedAt: "2026-10-15T00:00:00Z",
  dataOrigin: "SIMULATED_DATA",
  downloadAllowed: true,
} satisfies KnowledgeEntry;

const READER = {
  id: "00000000-0000-4000-8000-000000000001",
  email: "reader@example.test",
  displayName: "Pembaca",
  roles: ["staff"],
  permissions: ["knowledge:read"],
  teams: [{ id: "t1", code: "PSUN" }],
  allTeams: false,
  clearanceCode: "RESTRICTED",
} satisfies Principal;

afterEach(() => { vi.restoreAllMocks(); refresh.mockReset(); });

describe("DownloadPolicy", () => {
  it("memberi pembaca tautan unduhan hanya bila diizinkan", () => {
    const view = render(<DownloadPolicy entry={ENTRY} principal={READER} />);
    expect(screen.getByRole("link", { name: "Unduh Word" })).toHaveAttribute("href", `/api/exports/knowledge/${ENTRY.id}`);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();

    view.rerender(<DownloadPolicy entry={{ ...ENTRY, downloadAllowed: false }} principal={READER} />);
    expect(screen.getByText("Tidak bisa diunduh")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Unduh Word" })).not.toBeInTheDocument();
  });

  it("hanya memberi penanda kepada ketua tim pemilik", async () => {
    const lead = { ...READER, permissions: ["knowledge:read", "knowledge:endorse"] };
    const view = render(<DownloadPolicy entry={ENTRY} principal={{ ...lead, teams: [{ id: "t2", code: "PPSUN" }] }} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();

    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("{}", { status: 200 }));
    view.rerender(<DownloadPolicy entry={ENTRY} principal={lead} />);
    fireEvent.click(screen.getByRole("button", { name: "Tandai tidak bisa diunduh" }));
    await waitFor(() => expect(refresh).toHaveBeenCalledOnce());
    const request = JSON.parse(String((fetchMock.mock.calls[0]?.[1] as RequestInit).body));
    expect(request).toEqual({ path: `/knowledge/${ENTRY.id}/download-policy`, method: "POST", body: { revision: 4, downloadAllowed: false } });
  });
});
