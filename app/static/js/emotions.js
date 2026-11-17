// The emotion catalogue as the page needs it: valence, colour, name, face.
// Colours are mirrored as --emo-<key> in static/css/tokens.css.

import { t } from "./i18n.js";

// valence from -2 (very unpleasant) to 2 (very pleasant)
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
};

export const EMOTION_KEYS = Object.keys(EMOTIONS);

export const EMOTION_COLORS = {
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

export const TRIGGERS = [
  "school",
  "family",
  "friends",
  "relationships",
  "health",
  "sleep",
  "self",
  "future",
  "work",
  "other",
];

export const SUGGESTION_TYPES = [
  "breathing",
  "mindfulness",
  "relaxation",
  "journaling_prompt",
  "habit",
  "time_management",
  "study_break",
  "goal",
];

const CUSTOM_COLOR = "#8e86f2";

// `custom` is the list from GET /api/emotions for the user's own emotions:
// [{ key: "custom:12", name, valence, colour }]
let custom = {};

export function setCustomEmotions(list = []) {
  custom = {};
  for (const item of list) {
    if (item && typeof item.key === "string" && item.key.startsWith("custom:")) {
      custom[item.key] = item;
    }
  }
}

export function emotionName(key) {
  if (key in EMOTIONS) return t(`emotions.emotion.${key}`);
  return custom[key] ? custom[key].name : key;
}

export function emotionColor(key) {
  if (key in EMOTION_COLORS) return EMOTION_COLORS[key];
  return (custom[key] && (custom[key].colour || custom[key].color)) || CUSTOM_COLOR;
}

export function emotionValence(key) {
  if (key in EMOTIONS) return EMOTIONS[key];
  return custom[key] ? Number(custom[key].valence) || 0 : 0;
}

export function triggerName(key) {
  return TRIGGERS.includes(key) ? t(`emotions.trigger.${key}`) : key;
}

export function suggestionName(type) {
  return SUGGESTION_TYPES.includes(type) ? t(`emotions.suggestion.${type}`) : type;
}

// intensity-weighted mean valence, -2..2; only used to preview before saving
export function moodScore(emotions) {
  const total = emotions.reduce((sum, e) => sum + e.intensity, 0);
  if (!total) return 0;
  const weighted = emotions.reduce((sum, e) => sum + emotionValence(e.key) * e.intensity, 0);
  return Math.round((weighted / total) * 100) / 100;
}

const SVG = "http://www.w3.org/2000/svg";
const MOUTHS = {
  2: "M8.5 14.5c1.6 2.6 5.4 2.6 7 0",
  1: "M9 15c1.5 1.3 4.5 1.3 6 0",
  0: "M9 15.5h6",
  "-1": "M9 15.5h6",
  "-2": "M8.5 16.5c1.6-2.4 5.4-2.4 7 0",
};

// a small round face whose mouth follows the valence
export function emotionFace(key, size = 40) {
  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", size);
  svg.setAttribute("height", size);
  svg.setAttribute("aria-hidden", "true");

  const circle = document.createElementNS(SVG, "circle");
  circle.setAttribute("cx", 12);
  circle.setAttribute("cy", 12);
  circle.setAttribute("r", 11);
  circle.setAttribute("fill", emotionColor(key));
  svg.append(circle);

  for (const x of [9, 15]) {
    const eye = document.createElementNS(SVG, "circle");
    eye.setAttribute("cx", x);
    eye.setAttribute("cy", 10);
    eye.setAttribute("r", 1.2);
    eye.setAttribute("fill", "#25234a");
    svg.append(eye);
  }

  const valence = Math.max(-2, Math.min(2, Math.round(emotionValence(key))));
  const mouth = document.createElementNS(SVG, "path");
  mouth.setAttribute("d", MOUTHS[valence]);
  mouth.setAttribute("fill", "none");
  mouth.setAttribute("stroke", "#25234a");
  mouth.setAttribute("stroke-width", 1.6);
  mouth.setAttribute("stroke-linecap", "round");
  svg.append(mouth);
  return svg;
}

// <span class="chip chip-emotion">Stress</span>, tinted with the emotion's colour
export function emotionChip(key, intensity) {
  const chip = document.createElement("span");
  chip.className = "chip chip-emotion";
  chip.style.setProperty("--emo", emotionColor(key));
  chip.textContent = emotionName(key);
  if (intensity) chip.title = t("emotions.intensity", { value: intensity });
  return chip;
}
