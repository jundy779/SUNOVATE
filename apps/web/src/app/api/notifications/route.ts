import { NextResponse } from "next/server";
import type { AppNotification } from "@sunovate/contracts";
import { apiRequest, ApiRequestError } from "@/lib/api";

/** Same-origin read of the signed-in user's notifications; the API computes them per user. */
export async function GET() {
  try {
    const result = await apiRequest<AppNotification[]>("/notifications");
    return NextResponse.json(result, { headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    if (error instanceof ApiRequestError) {
      return NextResponse.json(error.body ?? { message: error.message }, { status: error.status });
    }
    return NextResponse.json({ message: "Notifikasi tidak dapat dimuat" }, { status: 500 });
  }
}
