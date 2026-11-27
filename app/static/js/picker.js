// Emotion picker: chips to choose emotions, each chosen one gets a 1-5 intensity
// (or a fixed 3 when the picker is made with intensity: false, for quick check-ins).
// Used by the mood tracker and by "correct the AI result".

import { el } from "./dom.js";
import { EMOTION_KEYS, emotionColor, emotionName } from "./emotions.js";
import { t } from "./i18n.js";

let uid = 0;

// options: { keys, selected: [{key, intensity}], max, onChange, label, intensity }
export function emotionPicker({ keys = EMOTION_KEYS, selected = [], max = 6, onChange, label, intensity: withIntensity = true } = {}) {
  const id = `picker-${(uid += 1)}`;
  const chosen = new Map(selected.map((e) => [e.key, e.intensity]));
  const chipsBox = el("div", { class: "chips", role: "group", "aria-labelledby": `${id}-label` });
  const sliders = el("div", { class: "stack-tight" });
  const root = el("div", { class: "stack" }, [
    el("p", { class: "label", id: `${id}-label`, text: label || t("mood.form.emotions") }),
    chipsBox,
    sliders,
  ]);

  const emit = () => onChange && onChange(value());

  function drawSliders() {
    if (!withIntensity) return;
    sliders.replaceChildren(
      ...[...chosen.entries()].map(([key, intensity]) => {
        const inputId = `${id}-${key.replace(/[^\w-]/g, "_")}`;
        const output = el("output", { for: inputId, class: "strong", text: String(intensity) });
        const range = el("input", {
          type: "range",
          min: "1",
          max: "5",
          step: "1",
          value: String(intensity),
          id: inputId,
          class: "range",
        });
        range.style.setProperty("--emo", emotionColor(key));
        range.addEventListener("input", () => {
          chosen.set(key, Number(range.value));
          output.textContent = range.value;
          emit();
        });
        return el("div", { class: "slider-row" }, [
          el("label", { for: inputId, text: t("mood.form.intensityOf", { name: emotionName(key) }) }),
          range,
          output,
        ]);
      }),
    );
  }

  function drawChips(list) {
    chipsBox.replaceChildren(
      ...list.map((key) => {
        const chip = el("button", {
          type: "button",
          class: "chip chip-emotion",
          "aria-pressed": String(chosen.has(key)),
          text: emotionName(key),
        });
        chip.style.setProperty("--emo", emotionColor(key));
        chip.addEventListener("click", () => {
          if (chosen.has(key)) chosen.delete(key);
          else if (chosen.size < max) chosen.set(key, 3);
          chip.setAttribute("aria-pressed", String(chosen.has(key)));
          drawSliders();
          emit();
        });
        return chip;
      }),
    );
  }

  function value() {
    return [...chosen.entries()].map(([key, intensity]) => ({ key, intensity }));
  }

  drawChips(keys);
  drawSliders();

  return {
    element: root,
    value,
    setKeys(list) {
      keys = list;
      for (const key of [...chosen.keys()]) if (!list.includes(key)) chosen.delete(key);
      drawChips(keys);
      drawSliders();
    },
    set(list) {
      chosen.clear();
      for (const e of list) chosen.set(e.key, e.intensity);
      drawChips(keys);
      drawSliders();
    },
  };
}
