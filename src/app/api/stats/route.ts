import type { NextRequest } from "next/server";
import { z } from "zod";
import { emptyStats, getStats } from "@/lib/stats";
import type { ApiError } from "@/lib/types";
import { findUserId } from "@/lib/user";

const daysSchema = z.coerce.number().int().min(1).max(365).default(30);

export async function GET(request: NextRequest) {
  const days = daysSchema.safeParse(
    request.nextUrl.searchParams.get("days") ?? undefined,
  );
  if (!days.success) {
    return Response.json({ error: "invalid days" } satisfies ApiError, {
      status: 400,
    });
  }

  // reading never creates a guest, a new visitor gets an empty mood map
  const userId = await findUserId();
  return Response.json(userId ? await getStats(userId, days.data) : emptyStats());
}
