import { z } from "zod";
import type { Prisma } from "@/generated/prisma/client";
import { routing, type Locale } from "@/i18n/routing";
import { analyzeEntry } from "@/lib/ai";
import { db } from "@/lib/db";
import { isEmotionKey, isTriggerKey, SUGGESTION_TYPES } from "@/lib/emotions";
import type {
  Analysis,
  ApiError,
  EmotionScore,
  EntryDTO,
  Intensity,
  Suggestion,
} from "@/lib/types";

export const newEntrySchema = z.object({
  text: z.string().trim().min(1).max(5000),
  locale: z.enum(routing.locales),
});

export const entryInclude = {
  emotions: true,
  triggers: true,
} satisfies Prisma.EntryInclude;

type EntryRow = Prisma.EntryGetPayload<{ include: typeof entryInclude }>;

export function jsonError(error: string, status: number) {
  const body: ApiError = { error };
  return Response.json(body, { status });
}

// the seeded demo data is shared by every visitor, so it can't be changed
export function demoReadOnly() {
  return jsonError("demo_read_only", 403);
}

// undefined when the body is not valid JSON, so the zod parse fails
export async function readJson(request: Request): Promise<unknown> {
  try {
    return await request.json();
  } catch {
    return undefined;
  }
}

export function findEntry(id: string, userId: string) {
  return db.entry.findFirst({ where: { id, userId }, include: entryInclude });
}

// null when the AI is unavailable, the entry is then saved without analysis
export async function tryAnalyze(
  text: string,
  locale: Locale,
): Promise<Analysis | null> {
  try {
    return await analyzeEntry(text, locale);
  } catch (err) {
    console.error("analysis failed", err);
    return null;
  }
}

// entry columns and relations for a finished analysis
export function analysisData(analysis: Analysis) {
  return {
    moodScore: analysis.moodScore,
    reflection: analysis.reflection,
    suggestions: JSON.stringify(analysis.suggestions),
    crisis: analysis.crisis,
    emotions: {
      create: analysis.emotions.map(({ key, intensity }) => ({ key, intensity })),
    },
    triggers: { create: analysis.triggers.map((key) => ({ key })) },
  };
}

const suggestionsSchema = z.array(
  z.object({ type: z.enum(SUGGESTION_TYPES), text: z.string() }),
);

function parseSuggestions(raw: string | null): Suggestion[] {
  if (!raw) return [];
  try {
    return suggestionsSchema.parse(JSON.parse(raw));
  } catch {
    return [];
  }
}

export function toEntryDTO(row: EntryRow): EntryDTO {
  const emotions: EmotionScore[] = [];
  for (const e of row.emotions) {
    if (isEmotionKey(e.key)) {
      emotions.push({ key: e.key, intensity: e.intensity as Intensity });
    }
  }

  const analysed =
    row.moodScore !== null && row.reflection !== null && emotions.length > 0;

  return {
    id: row.id,
    text: row.text,
    locale: row.locale === "en" ? "en" : "bg",
    createdAt: row.createdAt.toISOString(),
    analysis: analysed
      ? {
          emotions,
          triggers: row.triggers.map((t) => t.key).filter(isTriggerKey),
          moodScore: row.moodScore as number,
          reflection: row.reflection as string,
          suggestions: parseSuggestions(row.suggestions),
          crisis: row.crisis,
        }
      : null,
  };
}
