import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DeadlineTag, EmptyState, SimulatedLabel, TablePagination, pageFromParam } from "./page-elements";

describe("EmptyState", () => {
  it("renders an accessible status with the supplied message", () => {
    render(<EmptyState title="Belum ada hasil" description="Ubah kata pencarian." />);
    expect(screen.getByRole("status")).toHaveTextContent("Belum ada hasil");
    expect(screen.getByRole("status")).toHaveTextContent("Ubah kata pencarian.");
  });
});

describe("DeadlineTag", () => {
  it("conveys the deadline state as text, not color only", () => {
    render(<DeadlineTag state="OVERDUE" />);
    expect(screen.getByText("Terlambat")).toHaveClass("status-risk");
  });

  it("handles records without a due date", () => {
    render(<DeadlineTag state={null} />);
    expect(screen.getByText("Tanpa tenggat")).toBeInTheDocument();
  });
});

describe("SimulatedLabel", () => {
  it("shows a plain-language sample data label", () => {
    render(<SimulatedLabel />);
    expect(screen.getByText("Data contoh")).toBeInTheDocument();
  });
});

describe("TablePagination", () => {
  it("shows the visible range and links to the next page while keeping filters", () => {
    render(<TablePagination pathname="/knowledge" query={{ q: "lelang", status: "" }} page={1} pageSize={10} total={24} />);
    expect(screen.getByText("Menampilkan 1–10 dari 24")).toBeInTheDocument();
    expect(screen.getByText("Halaman 1 dari 3")).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Halaman berikutnya" })).toHaveAttribute("href", "/knowledge?q=lelang&halaman=2");
    expect(screen.queryByRole("link", { name: "Halaman sebelumnya" })).not.toBeInTheDocument();
  });

  it("drops the page number when going back to the first page", () => {
    render(<TablePagination pathname="/knowledge" page={2} pageSize={10} total={14} />);
    expect(screen.getByText("Menampilkan 11–14 dari 14")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Halaman sebelumnya" })).toHaveAttribute("href", "/knowledge");
    expect(screen.queryByRole("link", { name: "Halaman berikutnya" })).not.toBeInTheDocument();
  });

  it("reads invalid page numbers as the first page", () => {
    expect(pageFromParam(undefined)).toBe(1);
    expect(pageFromParam("abc")).toBe(1);
    expect(pageFromParam("-3")).toBe(1);
    expect(pageFromParam("4")).toBe(4);
  });
});
