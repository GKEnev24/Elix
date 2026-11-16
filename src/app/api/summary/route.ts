import type { NextRequest } from "next/server";
import { z } from "zod";
import { routing } from "@/i18n/routing";
import { weeklySummary, type SummaryEntry } from "@/lib/ai";
import { db } from "@/lib/db";
import { isEmotionKey, isTriggerKey } from "@/lib/emotions";
import type { EmotionScore, Intensity } from "@/lib/types";

const localeSchema = z.enum(routing.locales);

const WEEK_MS = 7 * 24 * 60 * 60 * 1000;

export async function GET(request: NextRequest) {
  const locale = localeSchema.safeParse(
    request.nextUrl.searchParams.get("locale") ?? routing.defaultLocale,
  );
  if (!locale.success) {
    return Response.json({ error: "locale must be bg or en" }, { status: 400 });
  }

  // read only: a visitor without the cookie simply has no entries yet
  const userId = request.cookies.get("elix_uid")?.value;
  if (!userId) return Response.json({ summary: null, entryCount: 0 });

  const rows = await db.entry.findMany({
    where: { userId, createdAt: { gte: new Date(Date.now() - WEEK_MS) } },
    orderBy: { createdAt: "asc" },
    include: { emotions: true, triggers: true },
  });
  if (rows.length === 0) return Response.json({ summary: null, entryCount: 0 });

  const entries: SummaryEntry[] = rows.map((row) => {
    const emotions: EmotionScore[] = [];
    for (const e of row.emotions) {
      if (isEmotionKey(e.key)) {
        emotions.push({ key: e.key, intensity: e.intensity as Intensity });
      }
    }
    return {
      text: row.text,
      createdAt: row.createdAt.toISOString(),
      analysis:
        row.moodScore === null
          ? null
          : {
              emotions,
              triggers: row.triggers.map((t) => t.key).filter(isTriggerKey),
              moodScore: row.moodScore,
            },
    };
  });

  try {
    const summary = await weeklySummary(entries, locale.data);
    return Response.json({ summary, entryCount: entries.length });
  } catch (err) {
    console.error("summary failed", err);
    return Response.json({ error: "Summary is not available right now" }, { status: 502 });
  }
}
