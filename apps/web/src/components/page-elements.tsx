import Link from "next/link";
import type { ReactNode } from "react";
import { useId } from "react";
import { DEADLINE_LABELS, type DeadlineState } from "@sunovate/shared-types";
import { UiIcon } from "@/components/ui-icons";
import { classificationLabel, reviewStateLabel } from "@/lib/ui-labels";

export function PageHeader({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <header className="page-header">
      <div>
        {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
        <h1>{title}</h1>
        <p className="lede">{description}</p>
      </div>
      {action}
    </header>
  );
}

export type Tone = "neutral" | "success" | "risk" | "warning";

/** Status is always conveyed by text; color only reinforces it. */
export function StatusTag({ children, tone = "neutral" }: { children: ReactNode; tone?: Tone }) {
  return <span className={`status status-${tone}`}>{children}</span>;
}

const DEADLINE_TONES: Record<DeadlineState, Tone> = {
  SAFE: "neutral",
  DUE_SOON: "warning",
  DUE_TODAY: "warning",
  OVERDUE: "risk",
  COMPLETED: "success",
};

export function DeadlineTag({ state }: { state: DeadlineState | null }) {
  if (!state) return <StatusTag>Tanpa tenggat</StatusTag>;
  return <StatusTag tone={DEADLINE_TONES[state]}>{DEADLINE_LABELS[state]}</StatusTag>;
}

const REVIEW_TONES: Record<string, Tone> = { OVERDUE: "risk", DUE_SOON: "warning", SCHEDULED: "neutral" };

export function ReviewTag({ state }: { state: string | null | undefined }) {
  return <StatusTag tone={state ? (REVIEW_TONES[state] ?? "neutral") : "neutral"}>{reviewStateLabel(state)}</StatusTag>;
}

/** Cover-and-metadata-only knowledge entry (DEC-20261221-01). */
export function CoverOnlyTag() {
  return <StatusTag>Hanya sampul</StatusTag>;
}

/** Readable in SUNOVATE, but no file can be taken out. */
export function NoDownloadTag() {
  return <StatusTag tone="warning">Tidak bisa diunduh</StatusTag>;
}

export function ClassificationTag({ code }: { code: string }) {
  return <span className="classification">{classificationLabel(code)}</span>;
}

export function SimulatedLabel() {
  return <span className="data-label">Data contoh</span>;
}

export function EmptyState({
  title = "Belum ada data",
  description = "Data akan tampil setelah sumber yang berwenang tersedia.",
}: {
  title?: string;
  description?: string;
}) {
  return (
    <section className="empty-state" role="status">
      <h2>{title}</h2>
      <p>{description}</p>
    </section>
  );
}

export function Panel({
  title,
  eyebrow,
  action,
  children,
}: {
  title: string;
  eyebrow?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  const headingId = useId();
  return (
    <section className="panel" aria-labelledby={headingId}>
      <div className="section-heading">
        <div>
          {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
          <h2 id={headingId}>{title}</h2>
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

/** Read a 1-based page number from the URL; anything invalid falls back to the first page. */
export function pageFromParam(value: string | undefined): number {
  const page = Number.parseInt(value ?? "", 10);
  return Number.isFinite(page) && page > 0 ? page : 1;
}

/**
 * Table footer from the wireframe: "Menampilkan 1-10 dari 24" with previous and next page links.
 * Page changes are plain links that keep the other filters, so it works without client scripts.
 */
export function TablePagination({
  pathname,
  query = {},
  page,
  pageSize,
  total,
  paramName = "halaman",
}: {
  pathname: string;
  query?: Record<string, string>;
  page: number;
  pageSize: number;
  total: number;
  paramName?: string;
}) {
  const pages = Math.max(1, Math.ceil(total / pageSize));
  const current = Math.min(Math.max(1, page), pages);
  const first = total ? (current - 1) * pageSize + 1 : 0;
  const last = Math.min(current * pageSize, total);
  const href = (target: number) => {
    const params = new URLSearchParams(Object.entries(query).filter(([, value]) => value));
    if (target > 1) params.set(paramName, String(target));
    const search = params.toString();
    return search ? `${pathname}?${search}` : pathname;
  };
  const step = (target: number, label: string, direction: "prev" | "next") =>
    target >= 1 && target <= pages && target !== current ? (
      <Link className={`pagination-step pagination-${direction}`} href={href(target)} aria-label={label} title={label}>
        <UiIcon name="chevron" />
      </Link>
    ) : (
      <span className={`pagination-step pagination-${direction}`} aria-disabled="true" title={label}>
        <UiIcon name="chevron" />
      </span>
    );
  return (
    <nav className="table-pagination" aria-label="Halaman tabel">
      <p>Menampilkan {first}–{last} dari {total}</p>
      <div>
        {step(current - 1, "Halaman sebelumnya", "prev")}
        <span aria-current="page">Halaman {current} dari {pages}</span>
        {step(current + 1, "Halaman berikutnya", "next")}
      </div>
    </nav>
  );
}
