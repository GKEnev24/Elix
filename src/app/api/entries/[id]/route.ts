import { db } from "@/lib/db";
import { getUserId } from "@/lib/user";
import { findEntry, jsonError, toEntryDTO } from "../shared";

type Context = { params: Promise<{ id: string }> };

export async function GET(_request: Request, { params }: Context) {
  const { id } = await params;
  const entry = await findEntry(id, await getUserId());
  if (!entry) return jsonError("entry not found", 404);
  return Response.json(toEntryDTO(entry));
}

export async function DELETE(_request: Request, { params }: Context) {
  const { id } = await params;
  const userId = await getUserId();
  const { count } = await db.entry.deleteMany({ where: { id, userId } });
  if (count === 0) return jsonError("entry not found", 404);
  return Response.json({ ok: true });
}
