import { NextResponse } from "next/server";
import { proxyDownload } from "@/lib/export-proxy";

const ENTRY_ID = /^[0-9a-f-]{36}$/;

/** Same-origin Word download of one entry; the API refuses entries marked as not downloadable. */
export async function GET(_request: Request, { params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!ENTRY_ID.test(id)) {
    return NextResponse.json({ code: "VALIDATION_ERROR", message: "Pengetahuan tidak dikenal" }, { status: 422 });
  }
  return proxyDownload(`/exports/knowledge/${id}`);
}
