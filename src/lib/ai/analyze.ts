import { z } from "zod";
import type { Locale } from "@/i18n/routing";
import {
  computeMoodScore,
  EMOTION_KEYS,
  isEmotionKey,
  isTriggerKey,
  SUGGESTION_TYPES,
  TRIGGERS,
  type SuggestionType,
  type TriggerKey,
} from "@/lib/emotions";
import type { Analysis, EmotionScore, Intensity, Suggestion } from "@/lib/types";
import { keywordCheck } from "./crisis";
import { chatJSON } from "./ollama";
import { analysisMessages, CRISIS_CHECK_PROMPT } from "./prompts";

// what the model is asked to produce (it does not compute moodScore)
const OUTPUT_SCHEMA = {
  type: "object",
  properties: {
    emotions: {
      type: "array",
      minItems: 1,
      maxItems: 4,
      items: {
        type: "object",
        properties: {
          key: { type: "string", enum: EMOTION_KEYS },
          intensity: { type: "integer", minimum: 1, maximum: 5 },
        },
        required: ["key", "intensity"],
      },
    },
    triggers: {
      type: "array",
      minItems: 1,
      maxItems: 3,
      items: { type: "string", enum: TRIGGERS },
    },
    reflection: { type: "string" },
    suggestions: {
      type: "array",
      minItems: 2,
      maxItems: 3,
      items: {
        type: "object",
        properties: {
          type: { type: "string", enum: SUGGESTION_TYPES },
          text: { type: "string" },
        },
        required: ["type", "text"],
      },
    },
    crisis: { type: "boolean" },
  },
  required: ["emotions", "triggers", "reflection", "suggestions", "crisis"],
};

// loose on purpose: unknown keys are dropped later instead of failing the parse
const modelOutput = z.object({
  emotions: z.array(z.object({ key: z.string(), intensity: z.number() })),
  triggers: z.array(z.string()),
  reflection: z.string().trim().min(1),
  suggestions: z.array(z.object({ type: z.string(), text: z.string() })),
  crisis: z.boolean(),
});

function isSuggestionType(value: string): value is SuggestionType {
  return (SUGGESTION_TYPES as readonly string[]).includes(value);
}

// some models leak a bit of JSON punctuation into the end of a string, like `.”}],"`
function cleanText(value: string): string {
  return value.replace(/["“”]?\s*[}\]][}\]{[,"“”\s]*$/, "").trim();
}

function toAnalysis(raw: unknown, keywordCrisis: boolean): Analysis {
  const parsed = modelOutput.parse(raw);

  const emotions: EmotionScore[] = [];
  for (const e of parsed.emotions) {
    const key = e.key.trim().toLowerCase();
    if (!isEmotionKey(key) || emotions.some((x) => x.key === key)) continue;
    const intensity = Math.min(5, Math.max(1, Math.round(e.intensity))) as Intensity;
    emotions.push({ key, intensity });
  }
  if (emotions.length === 0) throw new Error("no valid emotion in the model output");

  const triggers: TriggerKey[] = [];
  for (const t of parsed.triggers) {
    const key = t.trim().toLowerCase();
    if (isTriggerKey(key) && !triggers.includes(key)) triggers.push(key);
  }
  if (triggers.length === 0) triggers.push("other");

  const suggestions: Suggestion[] = [];
  for (const s of parsed.suggestions) {
    const type = s.type.trim().toLowerCase();
    const text = cleanText(s.text);
    if (isSuggestionType(type) && text) suggestions.push({ type, text });
  }
  if (suggestions.length < 2) throw new Error("not enough valid suggestions in the model output");

  const top = emotions.slice(0, 4);
  return {
    emotions: top,
    triggers: triggers.slice(0, 3),
    moodScore: computeMoodScore(top),
    reflection: cleanText(parsed.reflection) || parsed.reflection,
    suggestions: suggestions.slice(0, 3),
    crisis: keywordCrisis || parsed.crisis,
  };
}

// used only when the keyword check fires and the model gives nothing usable,
// so the support card is still shown
const CRISIS_FALLBACK: Record<Locale, Pick<Analysis, "reflection" | "suggestions">> = {
  bg: {
    reflection:
      "Това, което си написал, звучи много тежко и е важно, че го изрече. Не е нужно да носиш това сам.",
    suggestions: [
      { type: "social", text: "Говори още днес с възрастен, на когото имаш доверие." },
      { type: "breathing", text: "Поеми бавно дъх няколко пъти, докато стигнеш до някого." },
    ],
  },
  en: {
    reflection:
      "What you wrote sounds really heavy, and it matters that you put it into words. You do not have to carry this alone.",
    suggestions: [
      { type: "social", text: "Talk to an adult you trust today." },
      { type: "breathing", text: "Take a few slow breaths while you reach out to someone." },
    ],
  },
};

function crisisFallback(locale: Locale): Analysis {
  const emotions: EmotionScore[] = [{ key: "sadness", intensity: 5 }];
  return {
    emotions,
    triggers: ["other"],
    moodScore: computeMoodScore(emotions),
    ...CRISIS_FALLBACK[locale],
    crisis: true,
  };
}

const CRISIS_CHECK_SCHEMA = {
  type: "object",
  properties: { evidence: { type: "string" }, crisis: { type: "boolean" } },
  required: ["evidence", "crisis"],
};

const crisisCheckOutput = z.object({ crisis: z.boolean() });

// The model sometimes marks plain heartbreak as a crisis. Ask it one focused
// question before showing the support card; if the check fails, keep the flag.
async function confirmCrisis(text: string): Promise<boolean> {
  try {
    const raw = await chatJSON(
      [
        { role: "system", content: CRISIS_CHECK_PROMPT },
        { role: "user", content: text },
      ],
      CRISIS_CHECK_SCHEMA,
    );
    return crisisCheckOutput.parse(raw).crisis;
  } catch {
    return true;
  }
}

export async function analyzeEntry(text: string, locale: Locale): Promise<Analysis> {
  const keywordCrisis = keywordCheck(text);
  const messages = analysisMessages(text, locale);

  let lastError: unknown;
  for (let attempt = 0; attempt < 2; attempt++) {
    try {
      const analysis = toAnalysis(await chatJSON(messages, OUTPUT_SCHEMA), keywordCrisis);
      if (analysis.crisis && !keywordCrisis) {
        analysis.crisis = await confirmCrisis(text);
      }
      return analysis;
    } catch (err) {
      lastError = err;
    }
  }

  if (keywordCrisis) return crisisFallback(locale);
  throw new Error("AI analysis failed", { cause: lastError });
}
