// The journal entry form (templates/_journal_form.html): text, title, emotion
// and activity tags, date. Calls onSaved with the saved entry.

import { api } from "./api.js";
import { busy, el } from "./dom.js";
import { EMOTION_KEYS, emotionColor, emotionName } from "./emotions.js";
import { t } from "./i18n.js";

const $ = (id) => document.getElementById(id);

function localInputValue(date = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

// options: { entry (to edit), aiConsent, onSaved(entry), onCancel() }
export function setupJournalForm({ entry = null, aiConsent = true, onSaved, onCancel, emotionKeys = EMOTION_KEYS } = {}) {
  const form = $("entry-form");
  const body = $("entry-body");
  const counter = $("entry-counter");
  const emotionTags = new Set(entry ? entry.emotion_tags : []);
  const activityTags = new Set(entry ? entry.activity_tags : []);

  $("entry-title").value = entry ? entry.title || "" : "";
  body.value = entry ? entry.body : "";
  $("entry-when").value = localInputValue(entry ? new Date(entry.occurred_at) : new Date());
  // the optional extras stay folded away unless the entry already uses them
  $("entry-more").open = Boolean(entry && (entry.title || (entry.activity_tags || []).length));

  // a small meter instead of a bare character count: one sentence is already enough
  const meterFill = el("span", { class: "write-meter-fill" });
  const meterText = el("span", {});
  const meter = el("div", { class: "write-meter", "aria-hidden": "true" }, [el("span", { class: "write-meter-bar" }, [meterFill]), meterText]);
  counter.before(meter);
  const count = () => {
    const text = body.value.trim();
    const enough = text.length >= 40 || /[.!?…]\s*\S/.test(text) || /\S[.!?…]$/.test(text);
    meterFill.style.width = `${Math.min(100, Math.round((text.length / 40) * 100))}%`;
    meter.classList.toggle("is-enough", enough);
    meterText.textContent = !text ? t("journal.form.meterStart") : enough ? t("journal.form.meterEnough") : t("journal.form.meterGoing");
    counter.textContent = t("journal.form.counter", { count: body.value.length });
  };
  body.addEventListener("input", count);
  count();

  // emotion tags, chosen as chips
  const emotionBox = $("entry-emotions");
  emotionBox.replaceChildren(
    el("p", { class: "label", id: "entry-emotions-label", text: t("journal.form.emotionTags") }),
    el(
      "div",
      { class: "chips", role: "group", "aria-labelledby": "entry-emotions-label" },
      emotionKeys.map((key) => {
        const chip = el("button", { type: "button", class: "chip chip-emotion", "aria-pressed": String(emotionTags.has(key)), text: emotionName(key) });
        chip.style.setProperty("--emo", emotionColor(key));
        chip.addEventListener("click", () => {
          if (emotionTags.has(key)) emotionTags.delete(key);
          else if (emotionTags.size < 8) emotionTags.add(key);
          chip.setAttribute("aria-pressed", String(emotionTags.has(key)));
        });
        return chip;
      }),
    ),
  );

  // activity tags, typed in
  const list = $("entry-activity-list");
  const input = $("entry-activity");
  function drawActivities() {
    list.replaceChildren(
      ...[...activityTags].map((tag) => {
        const remove = el("button", { type: "button", class: "chip-x", "aria-label": t("journal.form.removeTag", { tag }), text: "×" });
        remove.addEventListener("click", () => {
          activityTags.delete(tag);
          drawActivities();
          input.focus();
        });
        return el("span", { class: "chip" }, [el("span", { text: tag }), remove]);
      }),
    );
  }
  function addActivity() {
    const tag = input.value.trim().slice(0, 40);
    if (tag && activityTags.size < 8) activityTags.add(tag);
    input.value = "";
    drawActivities();
  }
  $("entry-activity-add").onclick = addActivity;
  input.onkeydown = (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      addActivity();
    }
  };
  drawActivities();

  $("entry-cancel").onclick = () => onCancel && onCancel();

  const save = $("entry-save");
  const error = $("entry-error");
  const bodyError = $("entry-body-error");

  form.onsubmit = async (event) => {
    event.preventDefault();
    error.hidden = true;
    const text = body.value.trim();
    bodyError.textContent = text ? "" : t("journal.form.bodyRequired");
    bodyError.hidden = Boolean(text);
    if (!text) {
      body.setAttribute("aria-invalid", "true");
      body.focus();
      return;
    }
    body.removeAttribute("aria-invalid");

    const payload = {
      title: $("entry-title").value.trim() || null,
      body: text,
      emotion_tags: [...emotionTags],
      activity_tags: [...activityTags],
      occurred_at: $("entry-when").value ? new Date($("entry-when").value).toISOString() : undefined,
    };

    await busy(save, aiConsent ? t("journal.form.saving") : t("journal.form.savingPlain"), async () => {
      try {
        const saved = entry ? await api.patch(`/journal/${encodeURIComponent(entry.id)}`, payload) : await api.post("/journal", payload);
        onSaved && onSaved(saved);
      } catch (problem) {
        error.textContent = problem.message || t("common.errors.generic");
        error.hidden = false;
      }
    });
  };

  return { focus: () => body.focus() };
}
