import { z } from "zod";
import type { Locale } from "@/i18n/routing";
import type { Analysis } from "@/lib/types";
import { chatJSON } from "./ollama";
import { summarySystemPrompt } from "./prompts";

// an EntryDTO fits this shape
export interface SummaryEntry {
  text: string;
  createdAt: string; // ISO
  analysis: Pick<Analysis, "emotions" | "triggers" | "moodScore"> | null;
}

const OUTPUT_SCHEMA = {
  type: "object",
  properties: { summary: { type: "string" } },
  required: ["summary"],
};

const modelOutput = z.object({ summary: z.string().trim().min(1) });

const MAX_ENTRIES = 30;
const MAX_TEXT = 400;

function describe(entry: SummaryEntry): string {
  const date = new Date(entry.createdAt);
  const day = date.toLocaleDateString("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
  });
  const text =
    entry.text.length > MAX_TEXT ? `${entry.text.slice(0, MAX_TEXT)}…` : entry.text;

  const lines = [`${day}`];
  if (entry.analysis) {
    const emotions = entry.analysis.emotions
      .map((e) => `${e.key} (${e.intensity}/5)`)
      .join(", ");
    lines.push(`emotions: ${emotions}`);
    lines.push(`triggers: ${entry.analysis.triggers.join(", ")}`);
    lines.push(`mood: ${entry.analysis.moodScore}`);
  }
  lines.push(`entry: ${text.replace(/\s+/g, " ")}`);
  return lines.join("\n");
}

export async function weeklySummary(
  entries: SummaryEntry[],
  locale: Locale,
): Promise<string> {
  if (entries.length === 0) throw new Error("no entries to summarise");

  const ordered = [...entries]
    .sort((a, b) => a.createdAt.localeCompare(b.createdAt))
    .slice(-MAX_ENTRIES);

  const messages = [
    { role: "system" as const, content: summarySystemPrompt(locale) },
    { role: "user" as const, content: ordered.map(describe).join("\n\n") },
  ];

  let lastError: unknown;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      return modelOutput.parse(await chatJSON(messages, OUTPUT_SCHEMA)).summary;
    } catch (err) {
      lastError = err;
    }
  }
  throw new Error("AI summary failed", { cause: lastError });
}
