import { describe, expect, it } from "vitest";
import {
  relationLabel,
  auditActionLabel,
  auditEntityLabel,
  classificationLabel,
  knowledgeStatusLabel,
  knowledgeTypeLabel,
  outcomeLabel,
  permissionLabel,
  providerDescription,
  providerLabel,
  providerModeLabel,
  roleLabel,
  sourceNoteLabel,
} from "./ui-labels";

describe("plain-language interface labels", () => {
  it("translates internal codes before they reach users", () => {
    expect(classificationLabel("RESTRICTED")).toBe("Terbatas");
    expect(sourceNoteLabel("SIMULATED_DATA - bukan dokumen resmi")).toBe("Data contoh - bukan dokumen resmi");
    expect(sourceNoteLabel(null)).toBe("-");
    expect(knowledgeStatusLabel("IN_REVIEW")).toBe("Dalam pemeriksaan");
    expect(knowledgeTypeLabel("LESSON_LEARNED")).toBe("Catatan pembelajaran");
    expect(roleLabel("knowledge_coordinator")).toBe("Koordinator pengetahuan");
    expect(permissionLabel("hermes:query")).toBe("Bertanya kepada SAVI AI");
    expect(auditActionLabel("AI_QUERY")).toBe("Bertanya kepada SAVI");
    expect(auditEntityLabel("pending_matter")).toBe("Hal yang perlu ditindaklanjuti");
    expect(outcomeLabel("SUCCESS")).toBe("Berhasil");
    expect(providerLabel("HermesClient")).toBe("Percakapan SAVI AI");
    expect(providerDescription("AIProvider")).toContain("bahan yang telah lolos pemeriksaan");
    expect(providerModeLabel("DEVELOPMENT")).toBe("Simulasi pengembangan");
  });

  it("uses safe generic labels for unknown internal codes", () => {
    expect(classificationLabel("UNKNOWN")).toBe("Belum ditetapkan");
    expect(permissionLabel("internal:new_permission")).toBe("Kewenangan lainnya");
    expect(auditEntityLabel("new_entity")).toBe("Data SUNOVATE");
    expect(providerLabel("UnknownProvider")).toBe("Layanan pendukung lainnya");
    expect(providerDescription("UnknownProvider")).not.toContain("UnknownProvider");
    expect(providerModeLabel("UNKNOWN")).toBe("Status belum diketahui");
  });

  it("names relations from the point of view of the entry being read", () => {
    expect(relationLabel("REVOKES", "INCOMING", null)).toBe("Dicabut oleh");
    expect(relationLabel("REVOKES", "INCOMING", "Pasal 10 ayat (2)")).toBe("Dicabut sebagian oleh");
    expect(relationLabel("REVOKES", "OUTGOING", "Pasal 10 ayat (2)")).toBe("Mencabut sebagian");
    expect(relationLabel("IMPLEMENTS", "OUTGOING", null)).toBe("Melaksanakan");
    expect(relationLabel("AMENDS", "INCOMING", "Pasal 3")).toBe("Diubah oleh");
    expect(relationLabel("UNKNOWN", "INCOMING", null)).toBe("Terkait dengan");
  });
});
