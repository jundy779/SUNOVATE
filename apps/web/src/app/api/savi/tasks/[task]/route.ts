import { NextResponse } from "next/server";
import { z } from "zod";
import { apiRequest, ApiRequestError } from "@/lib/api";
import { rejectCrossSite } from "@/lib/request-guard";

const optional = (max: number) => z.string().max(max).optional();

/** SAVI administrative drafts that take the employee's input; limits mirror the API. */
const schemas = {
  "meeting-notes": z.object({
    title: z.string().min(3).max(200),
    meetingDate: z.string().regex(/^\d{4}-\d{2}-\d{2}$/),
    place: optional(200),
    participants: optional(2000),
    notes: z.string().min(10).max(8000),
  }),
  memo: z.object({
    letterType: z.enum(["NOTA_DINAS", "SURAT"]),
    recipient: z.string().min(3).max(300),
    sender: z.string().min(3).max(300),
    subject: z.string().min(3).max(300),
    nature: z.enum(["Biasa", "Segera", "Sangat Segera"]),
    attachment: optional(200),
    points: z.string().min(10).max(6000),
  }),
  "close-out-note": z.object({
    activity: z.string().min(3).max(200),
    period: z.string().min(3).max(100),
    result: z.string().min(10).max(1500),
    wentWell: optional(2000),
    obstacles: optional(2000),
    lessons: z.string().min(5).max(2000),
    recommendations: optional(2000),
  }),
  "document-summary": z.object({ knowledgeId: z.string().uuid() }),
} as const;

type TaskPath = keyof typeof schemas;

export async function POST(request: Request, { params }: { params: Promise<{ task: string }> }) {
  const blocked = rejectCrossSite(request, { json: true });
  if (blocked) return blocked;
  const { task } = await params;
  if (!Object.hasOwn(schemas, task)) {
    return NextResponse.json({ code: "NOT_FOUND", message: "Tugas tidak dikenal" }, { status: 404 });
  }
  const parsed = schemas[task as TaskPath].safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return NextResponse.json({ code: "VALIDATION_ERROR", message: "Input tidak valid" }, { status: 422 });
  }
  try {
    const result = await apiRequest(`/savi/tasks/${task}`, { method: "POST", body: JSON.stringify(parsed.data) });
    return NextResponse.json(result, { status: 201, headers: { "Cache-Control": "no-store" } });
  } catch (error) {
    const status = error instanceof ApiRequestError ? error.status : 500;
    const body = error instanceof ApiRequestError ? error.body : null;
    return NextResponse.json(body ?? { code: "HTTP_ERROR", message: "Permintaan gagal" }, { status });
  }
}
