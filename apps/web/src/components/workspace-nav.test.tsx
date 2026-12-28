import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WorkspaceNav } from "./workspace-nav";

let pathname = "/dashboard";
vi.mock("next/navigation", () => ({ usePathname: () => pathname }));

describe("WorkspaceNav", () => {
  it("membuka menu lewat satu tombol dan menutupnya saat halaman berganti atau Escape ditekan", () => {
    const view = render(<WorkspaceNav permissions={["work:read", "knowledge:read"]} />);
    const nav = screen.getByRole("navigation", { name: "Navigasi utama" });
    const button = screen.getByRole("button", { name: "Menu" });
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveAttribute("aria-controls", nav.id);

    fireEvent.click(button);
    expect(screen.getByRole("button", { name: "Tutup" })).toHaveAttribute("aria-expanded", "true");
    expect(nav).toHaveAttribute("data-open", "true");
    fireEvent.keyDown(button, { key: "Escape" });
    expect(nav).toHaveAttribute("data-open", "false");

    fireEvent.click(button);
    pathname = "/knowledge";
    view.rerender(<WorkspaceNav permissions={["work:read", "knowledge:read"]} />);
    expect(nav).toHaveAttribute("data-open", "false");
    expect(screen.getByRole("link", { name: "Basis Pengetahuan" })).toHaveAttribute("aria-current", "page");
  });
});
