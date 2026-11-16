import type { NextRequest } from "next/server";
import { z } from "zod";
import { getStats } from "@/lib/stats";
import type { ApiError } from "@/lib/types";
import { getUserId } from "@/lib/user";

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

  const stats = await getStats(await getUserId(), days.data);
  return Response.json(stats);
}
