// Local stand-in for /api/entries, kept in localStorage.
// Used only while the real routes do not exist yet (see api.ts).
import type { Locale } from "@/i18n/routing";
import {
  computeMoodScore,
  type EmotionKey,
  type TriggerKey,
} from "@/lib/emotions";
import type { Analysis, EntriesPage, EntryDTO } from "@/lib/types";

const KEY = "linx_mock_entries";

const RULES: { words: string[]; emotion: EmotionKey; trigger: TriggerKey }[] = [
  {
    words: ["test", "exam", "school", "grade", "тест", "изпит", "училище", "контролно", "оценка"],
    emotion: "stress",
    trigger: "school",
  },
  {
    words: ["tired", "sleep", "slept", "уморен", "сън", "спах", "спя"],
    emotion: "tiredness",
    trigger: "sleep",
  },
  {
    words: ["alone", "lonely", "сам", "самот"],
    emotion: "loneliness",
    trigger: "friends",
  },
  {
    words: ["happy", "great", "fun", "щастлив", "радвам", "супер", "забав"],
    emotion: "joy",
    trigger: "friends",
  },
];

const CRISIS_WORDS = ["suicide", "kill myself", "end my life", "самоубий", "да умра", "да се убия"];

const TEXTS = {
  bg: {
    reflection:
      "Изглежда днес ти се е събрало доста. Добре е, че го записа, това вече е крачка към по-ясна картина.",
    breathing: "Направи една минута бавно дишане, преди да продължиш.",
    planning: "Запиши едно малко нещо, което можеш да свършиш днес.",
    social: "Пиши на човек, с когото ти е спокойно.",
  },
  en: {
    reflection:
      "It sounds like a lot piled up today. Writing it down is already a step towards seeing it more clearly.",
    breathing: "Take one minute of slow breathing before you carry on.",
    planning: "Write down one small thing you can get done today.",
    social: "Message someone you feel at ease with.",
  },
};

function analyse(text: string, locale: Locale): Analysis {
  const lower = text.toLowerCase();
  const hits = RULES.filter((r) => r.words.some((w) => lower.includes(w)));
  const emotions = hits.length
    ? hits.map((h, i) => ({
        key: h.emotion,
        intensity: (i === 0 ? 4 : 3) as 3 | 4,
      }))
    : [{ key: "confusion" as const, intensity: 3 as const }];
  const triggers: TriggerKey[] = hits.length
    ? [...new Set(hits.map((h) => h.trigger))].slice(0, 3)
    : ["other"];
  const s = TEXTS[locale];

  return {
    emotions,
    triggers,
    moodScore: computeMoodScore(emotions),
    reflection: s.reflection,
    suggestions: [
      { type: "breathing", text: s.breathing },
      { type: "planning", text: s.planning },
      { type: "social", text: s.social },
    ],
    crisis: CRISIS_WORDS.some((w) => lower.includes(w)),
  };
}

function read(): EntryDTO[] {
  try {
    return JSON.parse(localStorage.getItem(KEY) ?? "[]");
  } catch {
    return [];
  }
}

function write(entries: EntryDTO[]) {
  localStorage.setItem(KEY, JSON.stringify(entries));
}

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

export async function createEntry(
  text: string,
  locale: Locale,
): Promise<EntryDTO> {
  await wait(1500);
  const entry: EntryDTO = {
    id: crypto.randomUUID(),
    text,
    locale,
    createdAt: new Date().toISOString(),
    analysis: analyse(text, locale),
  };
  write([entry, ...read()]);
  return entry;
}

export async function listEntries(
  limit: number,
  cursor: string | null,
): Promise<EntriesPage> {
  await wait(300);
  const all = read();
  const start = cursor ? Number(cursor) : 0;
  const end = start + limit;
  return {
    entries: all.slice(start, end),
    nextCursor: end < all.length ? String(end) : null,
  };
}

export async function deleteEntry(id: string): Promise<void> {
  await wait(200);
  write(read().filter((e) => e.id !== id));
}

export async function reanalyzeEntry(id: string): Promise<EntryDTO> {
  await wait(1500);
  const all = read();
  const entry = all.find((e) => e.id === id);
  if (!entry) throw new Error("not found");
  entry.analysis = analyse(entry.text, entry.locale);
  write(all);
  return entry;
}
