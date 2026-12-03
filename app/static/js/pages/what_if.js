// "What would happen if…?": pick a situation, choose a reaction (or write your own),
// see the thoughts and feelings behind it, what may follow and a healthier way, then
// play it again with another choice. The situations come with the page texts; the
// local AI writes the analysis when the user allowed it, otherwise the prepared one shows.

import { api } from "../api.js";
import { clear, el } from "../dom.js";
import { emotionChip } from "../emotions.js";
import { t } from "../i18n.js";

const W = window.I18N.whatif;
const box = document.getElementById("whatif");
const locale = document.documentElement.lang === "en" ? "en" : "bg";
const LETTERS = ["A", "B", "C", "D", "E"];
const tried = new Map(); // scenario key -> Set of option keys already played

function triedSet(scenario) {
  if (!tried.has(scenario.key)) tried.set(scenario.key, new Set());
  return tried.get(scenario.key);
}

function styleBadge(style) {
  return style ? el("span", { class: `wi-style wi-style-${style}`, text: t(`whatif.style.${style}`) }) : null;
}

// ---------- 1. pick a situation ----------

function showPicker() {
  clear(box).append(
    el("h2", { class: "wi-heading", text: t("whatif.pick") }),
    el(
      "ul",
      { class: "plain-list wi-scenarios" },
      W.scenarios.map((s) => {
        const done = triedSet(s).size;
        const card = el("button", { type: "button", class: "wi-scenario" }, [
          el("span", { class: "wi-emoji", "aria-hidden": "true", text: s.emoji }),
          el("span", { class: "wi-scenario-title", text: s.title }),
          el("span", { class: "wi-scenario-text", text: s.situation }),
          done ? el("span", { class: "wi-progress", text: t("whatif.tried", { count: done, total: s.options.length }) }) : null,
        ]);
        card.addEventListener("click", () => showScene(s));
        return el("li", {}, [card]);
      }),
    ),
    el("p", { class: "small muted wi-private", text: t("whatif.private") }),
  );
}

// ---------- 2. the scene and the choices ----------

function sceneHead(s) {
  return el("div", { class: "card wi-scene" }, [
    el("div", { class: "row wi-scene-top" }, [
      el("span", { class: "wi-emoji wi-emoji-big", "aria-hidden": "true", text: s.emoji }),
      el("h2", { text: s.title }),
    ]),
    el("p", { class: "wi-bubble", text: s.situation }),
  ]);
}

function showScene(s) {
  const done = triedSet(s);
  const options = el(
    "ol",
    { class: "plain-list wi-options" },
    s.options.map((option, i) => {
      const was = done.has(option.key);
      const button = el("button", { type: "button", class: `wi-option${was ? " is-tried" : ""}` }, [
        el("span", { class: "wi-letter", "aria-hidden": "true", text: was ? "✓" : LETTERS[i] }),
        el("span", { class: "wi-option-text", text: option.text }),
        was ? styleBadge(option.style) : null,
      ]);
      button.addEventListener("click", () => choose(s, option, null));
      return el("li", {}, [button]);
    }),
  );

  const own = el("textarea", { class: "input wi-own-input", maxlength: "300", rows: "2", placeholder: t("whatif.ownPlaceholder"), id: "wi-own" });
  const send = el("button", { type: "button", class: "btn btn-secondary btn-small", text: t("whatif.ownSend") });
  send.addEventListener("click", () => {
    const text = own.value.trim();
    if (!text) {
      own.focus();
      return;
    }
    choose(s, null, text);
  });

  const back = el("button", { type: "button", class: "btn btn-ghost btn-small", text: `← ${t("whatif.other")}` });
  back.addEventListener("click", showPicker);

  clear(box).append(
    el("div", { class: "row row-between" }, [back, done.size ? el("span", { class: "wi-progress", text: t("whatif.tried", { count: done.size, total: s.options.length }) }) : null]),
    sceneHead(s),
    el("h3", { class: "wi-heading", text: t("whatif.how") }),
    options,
    el("div", { class: "card wi-own" }, [el("label", { for: "wi-own", class: "label", text: t("whatif.own") }), own, el("div", {}, [send])]),
  );
  box.querySelector(".wi-option").focus({ preventScroll: true });
}

// ---------- 3. what the choice shows ----------

function localAnswer(option) {
  return option
    ? { thought: option.thought, emotions: option.emotions, consequences: option.consequences, healthier: option.healthier, style: option.style, source: "prepared" }
    : { ...W.ownGeneric, emotions: [], style: null, source: "prepared" };
}

async function choose(s, option, own) {
  clear(box).append(
    sceneHead(s),
    el("div", { class: "card wi-thinking", role: "status" }, [el("span", { class: "wi-dots", "aria-hidden": "true" }), el("span", { text: t("whatif.thinking") })]),
  );
  let answer;
  try {
    answer = await api.post("/ai/whatif", { scenario: s.key, option: option ? option.key : null, own, locale });
  } catch {
    answer = localAnswer(option); // offline or limited: the prepared answer still teaches
  }
  if (option) triedSet(s).add(option.key);
  showResult(s, option, own, answer);
}

function showResult(s, option, own, answer) {
  const replay = el("button", { type: "button", class: "btn", text: `↺ ${t("whatif.replay")}` });
  replay.addEventListener("click", () => showScene(s));
  const other = el("button", { type: "button", class: "btn btn-ghost", text: t("whatif.other") });
  other.addEventListener("click", showPicker);

  const choice = el("div", { class: "card wi-choice" }, [
    el("p", { class: "label", text: t("whatif.how") }),
    el("p", { class: "wi-choice-text" }, [el("span", { text: option ? option.text : own }), styleBadge(answer.style)]),
  ]);

  const parts = answer.crisis
    ? []
    : [
        el("section", { class: "card wi-part wi-part-thoughts" }, [
          el("h3", {}, [el("span", { class: "wi-icon", "aria-hidden": "true", text: "💭" }), t("whatif.thoughts")]),
          el("p", { "data-translate": true, text: answer.thought }),
          answer.emotions && answer.emotions.length ? el("div", { class: "chips" }, answer.emotions.map((key) => emotionChip(key))) : null,
        ]),
        el("section", { class: "card wi-part wi-part-next" }, [
          el("h3", {}, [el("span", { class: "wi-icon", "aria-hidden": "true", text: "🔮" }), t("whatif.consequences")]),
          el("p", { "data-translate": true, text: answer.consequences }),
        ]),
        el("section", { class: "card wi-part wi-part-better" }, [
          el("h3", {}, [el("span", { class: "wi-icon", "aria-hidden": "true", text: "🌱" }), t("whatif.healthier")]),
          el("p", { "data-translate": true, text: answer.healthier }),
        ]),
      ];

  const help = s.help || answer.crisis ? el("div", { class: "card crisis wi-help", role: "note" }, [el("p", { class: "strong", text: t("whatif.help") })]) : null;
  const done = triedSet(s).size;

  clear(box).append(
    ...[sceneHead(s), choice, help].filter(Boolean),
    el("div", { class: "wi-parts" }, parts),
    el("p", { class: "small muted", text: answer.source === "ai" ? t("whatif.byAi") : t("whatif.prepared") }),
    el("div", { class: "row wi-actions" }, [replay, other, done ? el("span", { class: "wi-progress", text: t("whatif.tried", { count: done, total: s.options.length }) }) : null]),
  );
  replay.focus({ preventScroll: true });
  box.scrollIntoView({ behavior: "smooth", block: "start" });
}

showPicker();
