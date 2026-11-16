// value = valence, from -2 (very unpleasant) to 2 (very pleasant)
export const EMOTIONS = {
  joy: 2,
  gratitude: 2,
  pride: 2,
  excitement: 2,
  calm: 1,
  confusion: -1,
  tiredness: -1,
  disappointment: -1,
  sadness: -2,
  anxiety: -2,
  stress: -2,
  anger: -2,
  loneliness: -2,
  fear: -2,
} as const;

export type EmotionKey = keyof typeof EMOTIONS;
export const EMOTION_KEYS = Object.keys(EMOTIONS) as EmotionKey[];

export const TRIGGERS = [
  "school",
  "family",
  "friends",
  "relationships",
  "health",
  "sleep",
  "self",
  "future",
  "other",
] as const;
export type TriggerKey = (typeof TRIGGERS)[number];

export const SUGGESTION_TYPES = [
  "breathing",
  "planning",
  "rest",
  "social",
  "activity",
] as const;
export type SuggestionType = (typeof SUGGESTION_TYPES)[number];

// one fixed colour per emotion, used by chips and every chart
export const EMOTION_COLORS: Record<EmotionKey, string> = {
  joy: "#f6c445",
  gratitude: "#f29e6d",
  pride: "#e58fb1",
  excitement: "#f2775c",
  calm: "#7cc6a4",
  confusion: "#b9a7d6",
  tiredness: "#a9b4c2",
  disappointment: "#8fa3c8",
  sadness: "#6c8fd6",
  anxiety: "#9b7fd1",
  stress: "#d9745f",
  anger: "#c9504a",
  loneliness: "#6f7fa8",
  fear: "#58608f",
};

export function isEmotionKey(value: string): value is EmotionKey {
  return value in EMOTIONS;
}

export function isTriggerKey(value: string): value is TriggerKey {
  return (TRIGGERS as readonly string[]).includes(value);
}

// intensity-weighted mean valence, -2..2, rounded to 2 decimals
export function computeMoodScore(
  emotions: { key: EmotionKey; intensity: number }[],
): number {
  const total = emotions.reduce((sum, e) => sum + e.intensity, 0);
  if (total === 0) return 0;
  const weighted = emotions.reduce(
    (sum, e) => sum + EMOTIONS[e.key] * e.intensity,
    0,
  );
  return Math.round((weighted / total) * 100) / 100;
}
