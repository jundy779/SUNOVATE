"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { visibleNavItems } from "@/lib/navigation";
import { UiIcon, type IconName } from "@/components/ui-icons";

const icons: Record<string, IconName> = {
  "/dashboard": "home",
  "/knowledge": "book",
  "/approvals": "check",
  "/search": "search",
  "/dokumen-rahasia": "document",
  "/work-monitoring": "chart",
  "/savi-ai": "chat",
  "/savi-validation": "shield",
  "/admin": "settings",
};

const NAV_ID = "workspace-nav";

/**
 * Main menu. On wide screens it is always visible in the side bar; on phones it folds behind a
 * "Menu" button. The menu is open only for the page it was opened on, so navigating closes it.
 */
export function WorkspaceNav({ permissions }: { permissions: readonly string[] }) {
  const pathname = usePathname();
  const [openOn, setOpenOn] = useState<string | null>(null);
  const open = openOn === pathname;

  return (
    <>
      <button
        className="nav-toggle"
        type="button"
        aria-expanded={open}
        aria-controls={NAV_ID}
        onClick={() => setOpenOn(open ? null : pathname)}
        onKeyDown={(event) => { if (event.key === "Escape") setOpenOn(null); }}
      >
        <UiIcon name={open ? "close" : "menu"} />
        {open ? "Tutup" : "Menu"}
      </button>
      <nav id={NAV_ID} aria-label="Navigasi utama" data-open={open}>
        {visibleNavItems(permissions).map((item) => {
          const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
          return (
            <Link aria-current={active ? "page" : undefined} href={item.href} key={item.href} onClick={() => setOpenOn(null)}>
              <span className="nav-marker" aria-hidden="true" />
              <UiIcon className="nav-icon" name={icons[item.href] ?? "home"} />
              {item.label}
            </Link>
          );
        })}
      </nav>
    </>
  );
}
