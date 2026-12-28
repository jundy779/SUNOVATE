import type { KnowledgeEntry, Principal } from "@sunovate/contracts";

/**
 * Who may change what surrounds an entry (review date, relations). Ordinary staff only do so on a
 * draft they wrote (DEC-20261228-04). Cosmetic: the API enforces the same rule.
 */
export function canMaintain(entry: KnowledgeEntry, principal: Principal): boolean {
  const inTeam = principal.allTeams || principal.teams.some((team) => team.code === entry.ownerTeamCode);
  const ownDraft = entry.lifecycleStatus === "DRAFT" && entry.ownerUserId === principal.id;
  return inTeam && principal.permissions.includes("knowledge:update") && (ownDraft || principal.permissions.includes("document:version"));
}
