import { EMOTION_COLORS, EMOTIONS, type EmotionKey } from "@/lib/emotions";

// mouth shape by valence
const MOUTHS: Record<number, string> = {
  2: "M15 27 Q24 37 33 27",
  1: "M17 29 Q24 34 31 29",
  [-1]: "M18 31 H30",
  [-2]: "M16 33 Q24 26 32 33",
};

// soft gradient built from the fixed emotion colour
export function emotionGradient(key: EmotionKey) {
  const c = EMOTION_COLORS[key];
  return `linear-gradient(145deg, color-mix(in srgb, ${c} 26%, white), color-mix(in srgb, ${c} 58%, white))`;
}

export function EmotionFace({
  emotion,
  size = 44,
}: {
  emotion: EmotionKey;
  size?: number;
}) {
  return (
    <svg aria-hidden width={size} height={size} viewBox="0 0 48 48" fill="none">
      <circle cx="17" cy="20" r="2.6" fill="currentColor" />
      <circle cx="31" cy="20" r="2.6" fill="currentColor" />
      <path
        d={MOUTHS[EMOTIONS[emotion]]}
        stroke="currentColor"
        strokeWidth="2.6"
        strokeLinecap="round"
      />
    </svg>
  );
}
