import type { NextRequest } from "next/server";
import { z } from "zod";
import { db } from "@/lib/db";
import type { EntriesPage } from "@/lib/types";
import { DEMO_USER_ID, findUserId, getUserId } from "@/lib/user";
import {
  analysisData,
  entryInclude,
  demoReadOnly,
  jsonError,
  newEntrySchema,
  readJson,
  toEntryDTO,
  tryAnalyze,
} from "./shared";

const listSchema = z.object({
  limit: z.coerce.number().int().min(1).max(50).default(20),
  cursor: z.string().min(1).optional(),
});

export async function GET(request: NextRequest) {
  const params = request.nextUrl.searchParams;
  const query = listSchema.safeParse({
    limit: params.get("limit") ?? undefined,
    cursor: params.get("cursor") ?? undefined,
  });
  if (!query.success) return jsonError("invalid query", 400);
  const { limit, cursor } = query.data;

  // reading never creates a guest, a new visitor just has no entries
  const userId = await findUserId();
  if (!userId) {
    return Response.json({ entries: [], nextCursor: null } satisfies EntriesPage);
  }

  if (cursor) {
    const exists = await db.entry.findFirst({
      where: { id: cursor, userId },
      select: { id: true },
    });
    if (!exists) return jsonError("invalid cursor", 400);
  }

  // one extra row tells us if there is a next page
  const rows = await db.entry.findMany({
    where: { userId },
    orderBy: [{ createdAt: "desc" }, { id: "desc" }],
    take: limit + 1,
    ...(cursor ? { cursor: { id: cursor }, skip: 1 } : {}),
    include: entryInclude,
  });

  const page = rows.slice(0, limit);
  const body: EntriesPage = {
    entries: page.map(toEntryDTO),
    nextCursor: rows.length > limit ? page[page.length - 1].id : null,
  };
  return Response.json(body);
}

export async function POST(request: Request) {
  const input = newEntrySchema.safeParse(await readJson(request));
  if (!input.success) return jsonError("invalid entry", 400);
  const { text, locale } = input.data;

  const userId = await getUserId();
  if (userId === DEMO_USER_ID) return demoReadOnly();

  const analysis = await tryAnalyze(text, locale);

  const entry = await db.entry.create({
    data: {
      userId,
      text,
      locale,
      ...(analysis ? analysisData(analysis) : {}),
    },
    include: entryInclude,
  });

  return Response.json(toEntryDTO(entry), { status: 201 });
}
