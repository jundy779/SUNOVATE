import { describe, expect, it } from "vitest";
import { approvalStatusLabel } from "./approval-status";

describe("approvalStatusLabel", () => {
  it("calls a refused archive request refused and a refused draft returned", () => {
    expect(approvalStatusLabel("REJECTED", "KNOWLEDGE_ARCHIVE")).toBe("Ditolak");
    expect(approvalStatusLabel("REJECTED", "KNOWLEDGE_PUBLICATION")).toBe("Dikembalikan");
  });

  it("uses the same words for the other statuses and hides unknown codes", () => {
    expect(approvalStatusLabel("CANCELLED", "KNOWLEDGE_ARCHIVE")).toBe("Dibatalkan");
    expect(approvalStatusLabel("APPROVED", "KNOWLEDGE_PUBLICATION")).toBe("Disetujui");
    expect(approvalStatusLabel("SOMETHING_NEW", "KNOWLEDGE_ARCHIVE")).toBe("Status belum dikenal");
  });
});
