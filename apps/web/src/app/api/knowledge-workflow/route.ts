import { rejectCrossSite } from "@/lib/request-guard";
import { NextResponse } from "next/server";
import { apiRequest, ApiRequestError } from "@/lib/api";

const KNOWLEDGE_PATH = /^\/knowledge\/[0-9a-f-]{36}(\/submit)?$/;
const REVIEW_PATH = /^\/knowledge\/[0-9a-f-]{36}\/(review-schedule|download-policy|new-version|archive)$/;
const SECTIONS_PATH = /^\/knowledge\/[0-9a-f-]{36}\/sections$/;
const DECISION_PATH = /^\/approvals\/[0-9a-f-]{36}\/decision$/;
const RELATION_ADD_PATH = /^\/knowledge\/[0-9a-f-]{36}\/relations$/;
const RELATION_REMOVE_PATH = /^\/knowledge\/[0-9a-f-]{36}\/relations\/[0-9a-f-]{36}$/;

export async function POST(request: Request) {
  const blocked = rejectCrossSite(request, { json: true });
  if (blocked) return blocked;
  const payload = (await request.json()) as {
    path?: string;
    method?: "POST" | "PUT" | "PATCH" | "DELETE";
    body?: unknown;
  };
  const validKnowledgeUpdate = payload.method === "PATCH" && payload.path && KNOWLEDGE_PATH.test(payload.path) && !payload.path.endsWith("/submit");
  const validKnowledgeSubmit = payload.method === "POST" && payload.path && KNOWLEDGE_PATH.test(payload.path) && payload.path.endsWith("/submit");
  const validSections = payload.method === "PUT" && payload.path && SECTIONS_PATH.test(payload.path);
  const validCreate = payload.method === "POST" && payload.path === "/knowledge";
  const validDecision = payload.method === "POST" && payload.path && DECISION_PATH.test(payload.path);
  const validReview = payload.method === "POST" && payload.path && REVIEW_PATH.test(payload.path);
  const validRelationAdd = payload.method === "POST" && payload.path && RELATION_ADD_PATH.test(payload.path);
  const validRelationRemove = payload.method === "DELETE" && payload.path && RELATION_REMOVE_PATH.test(payload.path);
  if (!validKnowledgeUpdate && !validKnowledgeSubmit && !validSections && !validCreate && !validDecision && !validReview && !validRelationAdd && !validRelationRemove) {
    return NextResponse.json({ message: "Permintaan pengetahuan tidak valid" }, { status: 400 });
  }
  const path = payload.path as string;
  const method = payload.method as "POST" | "PUT" | "PATCH" | "DELETE";
  try {
    const result = await apiRequest(path, {
      method,
      body: method === "DELETE" ? undefined : JSON.stringify(payload.body ?? {}),
    });
    return NextResponse.json(result);
  } catch (error) {
    if (error instanceof ApiRequestError) {
      return NextResponse.json(error.body ?? { message: error.message }, { status: error.status });
    }
    return NextResponse.json({ message: "Perubahan tidak dapat disimpan" }, { status: 500 });
  }
}
