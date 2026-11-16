import type { Locale } from "@/i18n/routing";
import type { EmotionKey, SuggestionType, TriggerKey } from "./emotions";

export type Intensity = 1 | 2 | 3 | 4 | 5;

export interface EmotionScore {
  key: EmotionKey;
  intensity: Intensity;
}

export interface Suggestion {
  type: SuggestionType;
  text: string;
}

export interface Analysis {
  emotions: EmotionScore[]; // 1 to 4
  triggers: TriggerKey[]; // 1 to 3
  moodScore: number; // -2..2, computed in code with computeMoodScore
  reflection: string; // written in the locale of the entry
  suggestions: Suggestion[]; // 2 to 3
  crisis: boolean;
}

export interface EntryDTO {
  id: string;
  text: string;
  locale: Locale;
  createdAt: string; // ISO
  analysis: Analysis | null; // null when the analysis failed
}

export interface EntriesPage {
  entries: EntryDTO[];
  nextCursor: string | null;
}

export interface StatsDTO {
  totalEntries: number;
  topEmotions: { key: EmotionKey; count: number; avgIntensity: number }[];
  byWeekday: { weekday: number; avgMood: number; count: number }[]; // 0 = Monday
  byTrigger: { key: TriggerKey; count: number; avgMood: number }[];
  weeklyTrend: { weekStart: string; avgMood: number; count: number }[];
  daily: { date: string; avgMood: number; count: number }[];
}

export interface ApiError {
  error: string;
}
