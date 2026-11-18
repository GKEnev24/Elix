// The small data card under a chat reply that logged something:
// feelings with n/5, what they relate to, energy, and two actions:
// "correct" (edit the feelings) and "save as a check-in" (POST /api/moods).

import { api } from "./api.js";
import { busy, el, toast } from "./dom.js";
import { emotionColor, emotionName, moodScore, triggerName } from "./emotions.js";
import { t } from "./i18n.js";
import { emotionPicker } from "./picker.js";

function hasContent(log) {
  return Boolean(log && (log.event || (log.people && log.people.length) || (log.emotions && log.emotions.length) || (log.triggers && log.triggers.length) || log.energy));
}

function emotionChips(emotions) {
  return el(
    "div",
    { class: "chips" },
    emotions.map((e) => {
      const chip = el("span", { class: "chip chip-emotion", text: `${emotionName(e.key)} ${t("assistant.log.rating", { value: e.intensity })}` });
      chip.style.setProperty("--emo", emotionColor(e.key));
      return chip;
    }),
  );
}

// the 1..5 mood of a check-in, from the feelings (and the energy when there are none)
function moodFrom(log) {
  if (log.emotions.length) return Math.max(1, Math.min(5, Math.round(moodScore(log.emotions) + 3)));
  return log.energy || 3;
}

// returns an <li> for the message list, or null when nothing was logged
export function logCard(log) {
  if (!hasContent(log)) return null;
  const state = { ...log, emotions: [...(log.emotions || [])], triggers: [...(log.triggers || [])], people: [...(log.people || [])] };

  const body = el("div", { class: "stack-tight" });
  const actions = el("div", { class: "row" });
  const card = el("li", { class: "card log-card stack-tight animate-rise" }, [
    el("p", { class: "label", text: t("assistant.log.title") }),
    body,
    actions,
  ]);

  const row = (label, value) => el("div", {}, [el("dt", { text: label }), el("dd", {}, [value])]);

  function drawView() {
    const rows = [];
    if (state.event) rows.push(row(t("assistant.log.event"), el("span", { text: state.event })));
    if (state.people.length) rows.push(row(t("assistant.log.people"), el("span", { text: state.people.join(", ") })));
    if (state.emotions.length) rows.push(row(t("assistant.log.emotions"), emotionChips(state.emotions)));
    if (state.triggers.length) {
      rows.push(row(t("assistant.log.triggers"), el("div", { class: "chips" }, state.triggers.map((k) => el("span", { class: "chip chip-tone", text: triggerName(k) })))));
    }
    if (state.energy) rows.push(el("p", { class: "small muted", text: t("assistant.log.energy", { value: state.energy }) }));
    body.replaceChildren(el("dl", {}, rows));

    const correct = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("assistant.log.correct") });
    const save = el("button", { type: "button", class: "btn btn-secondary btn-small", text: t("assistant.log.save") });
    correct.addEventListener("click", drawEditor);
    save.addEventListener("click", () =>
      busy(save, t("common.state.saving"), async () => {
        if (!state.emotions.length) {
          toast(t("assistant.log.needEmotion"), "error");
          return;
        }
        try {
          await api.post("/moods", {
            mood: moodFrom(state),
            emotions: state.emotions.slice(0, 6),
            note: state.event ? state.event.slice(0, 500) : null,
          });
          toast(t("assistant.log.saved"), "success");
          save.remove();
        } catch (error) {
          toast(error.message, "error");
        }
      }),
    );
    actions.replaceChildren(correct, save);
  }

  function drawEditor() {
    const picker = emotionPicker({ selected: state.emotions, label: t("assistant.log.emotions") });
    const apply = el("button", { type: "button", class: "btn btn-small", text: t("assistant.log.apply") });
    const cancel = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("assistant.log.cancel") });
    apply.addEventListener("click", () => {
      const chosen = picker.value();
      if (!chosen.length) {
        toast(t("assistant.log.needEmotion"), "error");
        return;
      }
      state.emotions = chosen;
      drawView();
    });
    cancel.addEventListener("click", drawView);
    body.replaceChildren(picker.element);
    actions.replaceChildren(apply, cancel);
  }

  drawView();
  return card;
}
