import Link from "next/link";
import type { ApprovalRequest, KnowledgeEntry, Principal } from "@sunovate/contracts";
import {
  ClassificationTag,
  CoverOnlyTag,
  EmptyState,
  PageHeader,
  Panel,
  ReviewTag,
  SimulatedLabel,
  StatusTag,
} from "@/components/page-elements";
import { apiGet } from "@/lib/api";
import { formatDate, formatDateTime } from "@/lib/format";
import { knowledgeStatusLabel, knowledgeTypeLabel, sourceNoteLabel } from "@/lib/ui-labels";
import { KnowledgeWorkflow } from "./knowledge-workflow";
import { DownloadPolicy } from "./download-policy";
import { KnowledgeRelations } from "./relations";
import { ReviewSchedule } from "./review-schedule";
import { SectionEditor } from "./section-editor";
import { KnowledgeVersions } from "./versions";

export default async function KnowledgeDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const [{ data: entry }, { data: principal }] = await Promise.all([
    apiGet<KnowledgeEntry>(`/knowledge/${encodeURIComponent(id)}`),
    apiGet<Principal>("/auth/me"),
  ]);
  const approvals = principal.permissions.includes("approval:request") || principal.permissions.includes("approval:decide")
    ? (await apiGet<ApprovalRequest[]>("/approvals?pageSize=100")).data
    : [];
  const relationOptions =
    principal.permissions.includes("knowledge:update")
      ? (await apiGet<KnowledgeEntry[]>("/knowledge?pageSize=100")).data.map((item) => ({ id: item.id, title: item.title }))
      : [];
  // Newest first, so this is the latest request of each kind.
  const latest = (requestType: string) => approvals.find((item) => item.requestType === requestType && item.targetEntityId === entry.id) ?? null;
  const approval = latest("KNOWLEDGE_PUBLICATION");

  return (
    <>
      <nav aria-label="Breadcrumb" className="breadcrumb">
        <Link href="/knowledge">Basis Pengetahuan</Link> / <span>Detail</span>
      </nav>
      <PageHeader
        eyebrow={`Basis Pengetahuan · ${knowledgeTypeLabel(entry.knowledgeType)}`}
        title={entry.title}
        description={entry.summary}
        action={<SimulatedLabel />}
      />
      <dl className="detail-grid">
        <div>
          <dt>Status</dt>
          <dd>
            <StatusTag tone={entry.lifecycleStatus === "PUBLISHED" ? "success" : "neutral"}>
              {knowledgeStatusLabel(entry.lifecycleStatus)}
            </StatusTag>
          </dd>
        </div>
        <div>
          <dt>Klasifikasi</dt>
          <dd>
            <ClassificationTag code={entry.classificationCode} />
          </dd>
        </div>
        <div>
          <dt>Tim pemilik</dt>
          <dd>{entry.ownerTeamCode ?? "-"}</dd>
        </div>
        <div>
          <dt>Berbagi</dt>
          <dd>{entry.sharingScope === "DIRECTORATE" ? "Direktorat (bila terbit)" : "Tim pemilik"}</dd>
        </div>
        <div>
          <dt>Versi / revisi</dt>
          <dd>
            {entry.versionLabel} / r{entry.revision}
          </dd>
        </div>
        <div>
          <dt>Diperbarui</dt>
          <dd>{formatDateTime(entry.updatedAt)}</dd>
        </div>
        {entry.metadataOnly ? (
          <div>
            <dt>Isi dokumen</dt>
            <dd>
              <CoverOnlyTag />
            </dd>
          </div>
        ) : null}
        <div>
          <dt>Tinjau ulang</dt>
          <dd className="review-inline">
            {entry.nextReviewDate ? <span>{formatDate(entry.nextReviewDate)}</span> : null}
            <ReviewTag state={entry.reviewState} />
          </dd>
        </div>
      </dl>

      <KnowledgeVersions entry={entry} principal={principal} archiveRequest={latest("KNOWLEDGE_ARCHIVE")} />
      <KnowledgeWorkflow entry={entry} principal={principal} approval={approval} />
      <DownloadPolicy entry={entry} principal={principal} />
      <ReviewSchedule entry={entry} principal={principal} />
      <KnowledgeRelations entry={entry} principal={principal} options={relationOptions} />

      {entry.metadataOnly ? (
        <Panel title="Hanya sampul dan metadata" eyebrow="Dokumen sangat terbatas">
          <p className="panel-text">
            Isi dokumen ini tidak disimpan di SUNOVATE dan tidak dibaca SAVI AI. Yang tercatat hanya
            judul, nomor, pemilik, dan halaman sampul. Untuk dokumen aslinya, hubungi tim pemilik.
          </p>
        </Panel>
      ) : (
        <Panel title="Isi per bagian" eyebrow="Teks hasil pembacaan dokumen (contoh)">
          <SectionEditor entry={entry} principal={principal} />
          {entry.sections?.length ? (
            <ol className="sections">
              {entry.sections.map((section) => (
                <li key={section.index}>
                  <h3>{section.sectionLabel}</h3>
                  <p>{section.content}</p>
                </li>
              ))}
            </ol>
          ) : (
            <EmptyState title="Belum ada teks yang dapat ditampilkan" />
          )}
        </Panel>
      )}

      <Panel title="Referensi dokumen" eyebrow="Berkas tetap berada di penyimpanan resmi">
        {entry.documents?.length ? (
          <ul className="list">
            {entry.documents.map((doc) => (
              <li key={doc.id}>
                <strong>{doc.title}</strong>
                <span>
                  Lokasi berkas telah tercatat pada layanan penyimpanan yang disetujui.
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState title="Belum ada referensi dokumen" />
        )}
      </Panel>
      <p className="source-note">Sumber: {sourceNoteLabel(entry.sourceNote)}</p>
    </>
  );
}
