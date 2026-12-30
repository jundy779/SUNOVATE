/** Status words of the review queue. The filter covers both request types, so it names both outcomes. */
export const APPROVAL_STATUS_FILTERS: Record<string, string> = {
  PENDING: "Menunggu keputusan",
  APPROVED: "Disetujui",
  REJECTED: "Dikembalikan atau ditolak",
  CANCELLED: "Dibatalkan",
};

/** A refused draft goes back to its author; a refused archive request just ends (TASK-073). */
export function approvalStatusLabel(status: string, requestType: string): string {
  if (status === "REJECTED") return requestType === "KNOWLEDGE_ARCHIVE" ? "Ditolak" : "Dikembalikan";
  return APPROVAL_STATUS_FILTERS[status] ?? "Status belum dikenal";
}
