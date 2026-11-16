import type { Locale } from "@/i18n/routing";
import { db } from "@/lib/db";
import { getUserId } from "@/lib/user";
import {
  analysisData,
  entryInclude,
  findEntry,
  jsonError,
  toEntryDTO,
  tryAnalyze,
} from "../../shared";

type Context = { params: Promise<{ id: string }> };

export async function POST(_request: Request, { params }: Context) {
  const { id } = await params;
  const entry = await findEntry(id, await getUserId());
  if (!entry) return jsonError("entry not found", 404);

  // already analysed, nothing to retry
  const current = toEntryDTO(entry);
  if (current.analysis) return Response.json(current);

  const analysis = await tryAnalyze(entry.text, entry.locale as Locale);
  if (!analysis) return jsonError("analysis failed", 502);

  const [, , updated] = await db.$transaction([
    db.entryEmotion.deleteMany({ where: { entryId: id } }),
    db.entryTrigger.deleteMany({ where: { entryId: id } }),
    db.entry.update({
      where: { id },
      data: analysisData(analysis),
      include: entryInclude,
    }),
  ]);

  return Response.json(toEntryDTO(updated));
}
