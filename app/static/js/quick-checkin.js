// 10-second check-in: a floating button on every signed-in page opens a small
// dialog with mood 1-5, up to 3 feelings and an optional note. One tap saves it
// as a check-in (POST /api/checkin); feelings are optional.

import { celebrate } from "./celebrate.js";
import { api } from "./api.js";
import { crisisCard, el, toast } from "./dom.js";
import { emotionColor, emotionFace, emotionName } from "./emotions.js";
import { t } from "./i18n.js";

const MOOD_FACE = { 1: "sadness", 2: "disappointment", 3: "confusion", 4: "calm", 5: "joy" };
const QUICK = ["joy", "calm", "gratitude", "pride", "tiredness", "stress", "anxiety", "sadness", "anger", "loneliness"];
const MAX = 3;

// "12 days in a row", only from two days on
export function streakText(days) {
  if (!days || days < 2) return "";
  return t("dashboard.quick.streak", { count: days });
}

export function openQuickCheckin({ onSaved } = {}) {
  let mood = null;
  const chosen = new Set();

  const save = el("button", { type: "submit", class: "btn", text: t("dashboard.quick.save"), disabled: true });
  const cancel = el("button", { type: "button", class: "btn btn-ghost", text: t("common.dialog.cancel") });
  const update = () => {
    save.disabled = mood === null;
  };

  const moods = [1, 2, 3, 4, 5].map((value) => {
    const button = el("button", { type: "button", class: "moodbtn", "aria-pressed": "false" }, [
      emotionFace(MOOD_FACE[value], 36),
      el("span", { text: t(`dashboard.moodLabel.${value}`) }),
    ]);
    button.addEventListener("click", () => {
      mood = value;
      for (const other of moods) other.setAttribute("aria-pressed", String(other === button));
      update();
    });
    return button;
  });

  const chips = QUICK.map((key) => {
    const chip = el("button", { type: "button", class: "chip chip-emotion", "aria-pressed": "false", text: emotionName(key) });
    chip.style.setProperty("--emo", emotionColor(key));
    chip.addEventListener("click", () => {
      if (chosen.has(key)) chosen.delete(key);
      else if (chosen.size < MAX) chosen.add(key);
      else {
        toast(t("dashboard.quick.max", { max: MAX }), "info");
        return;
      }
      chip.setAttribute("aria-pressed", String(chosen.has(key)));
      update();
    });
    return chip;
  });

  const note = el("input", { class: "input", id: "quick-note", maxlength: "500", autocomplete: "off", placeholder: t("dashboard.quick.notePlaceholder") });

  const form = el("form", { class: "stack quick-form" }, [
    el("h2", { id: "quick-title", text: t("dashboard.quick.title") }),
    el("div", { class: "moodrow", role: "group", "aria-label": t("dashboard.checkin.moodGroup") }, moods),
    el("div", { class: "stack-tight" }, [
      el("p", { class: "small muted", id: "quick-hint", text: t("dashboard.quick.pick", { max: MAX }) }),
      el("div", { class: "chips", role: "group", "aria-describedby": "quick-hint" }, chips),
    ]),
    el("div", { class: "field" }, [el("label", { for: "quick-note", text: t("dashboard.quick.note") }), note]),
    el("div", { class: "row quick-actions" }, [save, cancel]),
  ]);

  const dialog = el("dialog", { class: "dialog quick-dialog", "aria-labelledby": "quick-title" }, [form]);
  const close = () => {
    dialog.close();
    dialog.remove();
  };
  cancel.addEventListener("click", close);
  dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    close();
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (save.disabled) return;
    save.disabled = true;
    try {
      const body = { mood };
      if (chosen.size) body.emotions = [...chosen].map((key) => ({ key, intensity: 3 }));
      if (note.value.trim()) body.note = note.value.trim();
      const saved = await api.post("/checkin", body);
      close();
      const streak = streakText(saved.streak_days);
      celebrate(streak ? `🔥 ${streak}` : `✨ ${t("dashboard.quick.saved")}`);
      if (saved.entry && saved.entry.crisis) showCrisis();
      if (onSaved) onSaved(saved);
    } catch (error) {
      toast(error.message, "error");
      update();
    }
  });

  document.body.append(dialog);
  dialog.showModal();
  moods[2].focus();
}

// the note matched the crisis check: the help numbers come first
function showCrisis() {
  const ok = el("button", { type: "button", class: "btn btn-secondary", text: t("common.dialog.close") });
  const dialog = el("dialog", { class: "dialog", "aria-label": t("common.crisis.title") }, [el("div", { class: "stack" }, [crisisCard(), ok])]);
  ok.addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => dialog.remove());
  document.body.append(dialog);
  dialog.showModal();
}

// the floating button in base.html
export function startQuickCheckin() {
  const fab = document.getElementById("quick-fab");
  if (!fab) return;
  fab.addEventListener("click", () =>
    openQuickCheckin({ onSaved: (saved) => document.dispatchEvent(new CustomEvent("elix:checkin", { detail: saved })) }),
  );
}
