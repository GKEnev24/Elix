import { db } from "@/lib/db";
import { DEMO_USER_ID, findUserId } from "@/lib/user";
import { demoReadOnly, findEntry, jsonError, toEntryDTO } from "../shared";

type Context = { params: Promise<{ id: string }> };

export async function GET(_request: Request, { params }: Context) {
  const { id } = await params;
  const userId = await findUserId();
  const entry = userId ? await findEntry(id, userId) : null;
  if (!entry) return jsonError("entry not found", 404);
  return Response.json(toEntryDTO(entry));
}

export async function DELETE(_request: Request, { params }: Context) {
  const { id } = await params;
  const userId = await findUserId();
  if (!userId) return jsonError("entry not found", 404);
  if (userId === DEMO_USER_ID) return demoReadOnly();

  const { count } = await db.entry.deleteMany({ where: { id, userId } });
  if (count === 0) return jsonError("entry not found", 404);
  return Response.json({ ok: true });
}
