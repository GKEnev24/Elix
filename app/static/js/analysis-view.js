// The analysis card: emotions, triggers, stress factors, topics, reflection,
// suggestions (or the crisis card), a "possible interpretation" label and the
// confirm-or-correct step. Used on the analysis page and on a journal entry.

import { api } from "./api.js";
import { busy, crisisCard, el, toast } from "./dom.js";
import { emotionColor, emotionFace, emotionName, suggestionName, triggerName } from "./emotions.js";
import { formatNumber, t } from "./i18n.js";
import { emotionPicker } from "./picker.js";

function section(title, children) {
  return el("section", { class: "stack-tight" }, [el("h3", { text: title }), ...[].concat(children)]);
}

function emotionTiles(emotions) {
  return el(
    "ul",
    { class: "tiles plain-list" },
    emotions.map((e, index) => {
      const tile = el("li", { class: "tile animate-pop" }, [
        el("span", { class: "animate-bob" }, [emotionFace(e.key, 40)]),
        el("span", { class: "strong", text: emotionName(e.key) }),
        el("span", { class: "dots", "aria-hidden": "true" }, [1, 2, 3, 4, 5].map((n) => el("i", { class: n <= e.intensity ? "on" : "" }))),
        el("span", { class: "small muted", text: t("emotions.intensity", { value: e.intensity }) }),
      ]);
      tile.style.setProperty("--emo", emotionColor(e.key));
      tile.style.animationDelay = `${index * 90}ms`;
      return tile;
    }),
  );
}

// own: free text from the entry or the model (shown in the page language), not a fixed key
function plainChips(items, tone = "", own = false) {
  return el("div", { class: "chips" }, items.map((text) => el("span", { class: `chip ${tone}`, "data-translate": own, text })));
}

function suggestions(list) {
  const items = el(
    "ul",
    { class: "suggestions plain-list" },
    list.map((s) =>
      el("li", {}, [
        el("span", { class: "suggestion-dot", "aria-hidden": "true" }),
        el("div", {}, [el("span", { class: "strong", text: `${suggestionName(s.type)}. ` }), el("span", { "data-translate": true, text: s.text })]),
      ]),
    ),
  );
  const hasBreathing = list.some((s) => s.type === "breathing");
  return [
    items,
    hasBreathing && el("div", {}, [el("a", { class: "btn btn-mint btn-small", href: "/activities#breathe", text: t("analysis.openBreathing") })]),
  ];
}

// the confirm / correct step; only for a saved entry
function confirmBlock(analysis, entryId, onChange) {
  const box = el("div", { class: "confirm stack-tight" });

  function showConfirmed() {
    const aiList = analysis.ai_emotions.map((e) => emotionName(e.key)).join(", ");
    box.replaceChildren(
      el("p", { class: "small muted", text: analysis.user_emotions ? t("analysis.confirm.aiWas", { list: aiList }) : t("analysis.confirm.confirmed") }),
    );
  }

  function showQuestion() {
    const yes = el("button", { type: "button", class: "btn btn-small", text: t("analysis.confirm.yes") });
    const fix = el("button", { type: "button", class: "btn btn-secondary btn-small", text: t("analysis.confirm.correct") });
    yes.addEventListener("click", () =>
      busy(yes, null, async () => {
        try {
          const updated = await api.post(`/journal/${encodeURIComponent(entryId)}/analysis/confirm`, {});
          toast(t("analysis.confirm.confirmed"), "success");
          onChange(updated.analysis || { ...analysis, confirmed: true });
        } catch (error) {
          toast(error.message, "error");
        }
      }),
    );
    fix.addEventListener("click", showEditor);
    box.replaceChildren(el("p", { class: "strong", text: t("analysis.confirm.question") }), el("div", { class: "row" }, [yes, fix]));
  }

  function showEditor() {
    const picker = emotionPicker({ selected: analysis.emotions, label: t("analysis.confirm.yours") });
    const save = el("button", { type: "button", class: "btn btn-small", text: t("analysis.confirm.save") });
    const cancel = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("analysis.confirm.cancel") });
    save.addEventListener("click", () => {
      const emotions = picker.value();
      if (!emotions.length) {
        toast(t("mood.form.needEmotion"), "error");
        return;
      }
      busy(save, null, async () => {
        try {
          const updated = await api.post(`/journal/${encodeURIComponent(entryId)}/analysis/confirm`, { emotions });
          toast(t("analysis.confirm.confirmed"), "success");
          onChange(updated.analysis || { ...analysis, emotions, user_emotions: emotions, confirmed: true });
        } catch (error) {
          toast(error.message, "error");
        }
      });
    });
    cancel.addEventListener("click", showQuestion);
    box.replaceChildren(picker.element, el("div", { class: "row" }, [save, cancel]));
  }

  if (analysis.confirmed) showConfirmed();
  else showQuestion();
  return box;
}

// options: { entryId } enables confirm/correct; returns an element
export function analysisCard(analysis, { entryId } = {}) {
  const wrap = el("div", { class: "analysis stack" });

  function draw(current) {
    const parts = [
      el("div", { class: "row row-between" }, [
        el("span", { class: "eyebrow", text: t("analysis.label") }),
        el("span", { class: "small muted", text: t("analysis.moodScore", { value: formatNumber(current.mood_score + 3) }) }),
      ]),
      el("p", { class: "small muted", text: t("analysis.labelHint") }),
      section(current.user_emotions ? t("analysis.confirm.yours") : t("analysis.emotions"), emotionTiles(current.emotions)),
    ];

    if (current.crisis) {
      parts.push(crisisCard());
    } else {
      if (current.triggers.length) parts.push(section(t("analysis.triggers"), plainChips(current.triggers.map(triggerName), "chip-tone")));
      if (current.stress_factors && current.stress_factors.length) parts.push(section(t("analysis.stressFactors"), plainChips(current.stress_factors, "", true)));
      if (current.topics && current.topics.length) parts.push(section(t("analysis.topics"), plainChips(current.topics, "", true)));
      if (current.reflection) parts.push(el("div", { class: "card card-reflection stack-tight" }, [el("h3", { text: t("analysis.reflection") }), el("p", { "data-translate": true, text: current.reflection })]));
      if (current.suggestions.length) parts.push(section(t("analysis.suggestions"), suggestions(current.suggestions)));
    }

    if (entryId) parts.push(confirmBlock(current, entryId, draw));
    parts.push(el("p", { class: "small muted", text: t("common.disclaimer") }));
    wrap.replaceChildren(...parts);
  }

  draw(analysis);
  return wrap;
}

// "compared with earlier entries"; data from GET /api/ai/compare
export function compareCard(data) {
  const lines = [el("p", { class: "strong", text: t(`analysis.compare.trend.${data.trend}`) })];
  const stress = t(`analysis.compare.stress.${data.stress_direction}`);
  if (!stress.startsWith("analysis.")) lines.push(el("p", { class: "muted", text: stress }));
  if (data.text) lines.push(el("p", { text: data.text }));
  const group = (label, items, name) =>
    items.length > 0 && el("div", { class: "stack-tight" }, [el("p", { class: "label", text: label }), plainChips(items.map(name))]);
  lines.push(
    group(t("analysis.compare.newEmotions"), data.new_emotions, emotionName),
    group(t("analysis.compare.newTopics"), data.new_topics, (x) => x),
    group(t("analysis.compare.repeated"), data.repeated_triggers, triggerName),
  );
  return el("section", { class: "card stack" }, [el("h2", { text: t("analysis.compare.title") }), ...lines]);
}

// asks once for AI consent; resolves to true when the user allows it
export function consentCard(onAllowed) {
  const allow = el("button", { type: "button", class: "btn", text: t("analysis.consent.allow") });
  const card = el("section", { class: "card card-highlight stack", role: "region", "aria-labelledby": "consent-title" }, [
    el("h2", { id: "consent-title", text: t("analysis.consent.title") }),
    el("p", { text: t("analysis.consent.text") }),
    el("div", { class: "row" }, [allow]),
  ]);
  allow.addEventListener("click", () =>
    busy(allow, null, async () => {
      try {
        await api.patch("/privacy", { ai_consent: true });
        toast(t("analysis.consent.done"), "success");
        card.remove();
        onAllowed();
      } catch (error) {
        toast(error.message, "error");
      }
    }),
  );
  return card;
}
