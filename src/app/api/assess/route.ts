import { runAssessment } from "@/lib/assess";
import type { AssessRequestBody } from "@/lib/types";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as AssessRequestBody;
    const result = await runAssessment(body);
    return Response.json(result, {
      headers: { "cache-control": "no-store" },
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Assessment failed";
    const status = /required|must be|out of range|too short|PIN/i.test(message) ? 400 : 502;
    return Response.json({ error: message }, { status });
  }
}
