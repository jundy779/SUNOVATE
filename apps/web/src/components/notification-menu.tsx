"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import type { AppNotification } from "@sunovate/contracts";
import { UiIcon } from "@/components/ui-icons";
import { formatDate } from "@/lib/format";

type LoadState = "loading" | "ready" | "error";

async function fetchNotifications(): Promise<AppNotification[]> {
  const response = await fetch("/api/notifications", { cache: "no-store" });
  if (!response.ok) throw new Error("Notifikasi tidak dapat dimuat");
  return ((await response.json()) as { data: AppNotification[] }).data;
}

/**
 * Bell in the top bar (DEC-20261221-03). Reloaded on every page change, because the layout that
 * holds it is not re-rendered when the user moves between pages; a notification therefore
 * disappears soon after the work behind it is done.
 */
export function NotificationMenu() {
  const pathname = usePathname();
  const [items, setItems] = useState<AppNotification[]>([]);
  const [state, setState] = useState<LoadState>("loading");
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);

  const load = useCallback(() => {
    fetchNotifications().then(
      (data) => { setItems(data); setState("ready"); },
      () => setState("error"),
    );
  }, []);

  // Close the panel when the page changes (adjusting state during render, not in an effect).
  const [seenPath, setSeenPath] = useState(pathname);
  if (seenPath !== pathname) {
    setSeenPath(pathname);
    setOpen(false);
  }

  useEffect(() => {
    let active = true;
    fetchNotifications().then(
      (data) => { if (active) { setItems(data); setState("ready"); } },
      () => { if (active) setState("error"); },
    );
    return () => { active = false; };
  }, [pathname]);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") setOpen(false); };
    const onClick = (event: MouseEvent) => {
      if (root.current && !root.current.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [open]);

  const count = items.length;
  const label = count ? `Notifikasi, ${count} perlu perhatian` : "Notifikasi";

  return (
    <div className="notification-menu" ref={root}>
      <button
        className="notification-button"
        type="button"
        aria-label={label}
        aria-expanded={open}
        aria-controls="notification-panel"
        onClick={() => { setOpen((value) => !value); if (!open) load(); }}
      >
        <UiIcon name="bell" />
        {count ? <span className="notification-count" aria-hidden="true">{count > 9 ? "9+" : count}</span> : null}
      </button>
      {open ? (
        <div className="notification-panel" id="notification-panel" role="region" aria-label="Notifikasi">
          <header>
            <strong>Notifikasi</strong>
            <span>Hilang sendiri setelah ditangani</span>
          </header>
          {state === "error" ? (
            <p className="notification-empty">Notifikasi tidak dapat dimuat. Coba lagi sebentar.</p>
          ) : state === "loading" && !count ? (
            <p className="notification-empty">Memuat…</p>
          ) : count ? (
            <ul>
              {items.map((item) => (
                <li key={item.key} className={`notification-${item.severity.toLowerCase()}`}>
                  <Link href={item.href} onClick={() => setOpen(false)}>
                    <strong>{item.title}</strong>
                    <span>
                      {item.detail}
                      {item.date ? ` · ${formatDate(item.date)}` : ""}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="notification-empty">Tidak ada yang perlu ditindaklanjuti saat ini.</p>
          )}
        </div>
      ) : null}
    </div>
  );
}
