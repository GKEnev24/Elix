// "Today: 3 small steps" on the dashboard: a short, finishable list with a progress
// ring, so there is always one clear next thing to do. Nothing new is stored on the
// server: the check-in and the journal come from the dashboard data, the breathing
// step from this browser (set when a breathing round is finished).

import { el } from "./dom.js";
import { t } from "./i18n.js";

const BREATH_KEY = "elix_breathed";

function todayKey(date = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

export function markBreathed() {
  try {
    localStorage.setItem(BREATH_KEY, todayKey());
  } catch {
    /* without storage the step just stays open */
  }
}

function breathedToday() {
  try {
    return localStorage.getItem(BREATH_KEY) === todayKey();
  } catch {
    return false;
  }
}

function ring(done, total) {
  const r = 26;
  const length = 2 * Math.PI * r;
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 64 64");
  svg.setAttribute("class", "today-ring");
  svg.setAttribute("aria-hidden", "true");
  for (const [name, extra] of [
    ["today-ring-track", {}],
    ["today-ring-fill", { "stroke-dasharray": length, "stroke-dashoffset": length * (1 - done / total) }],
  ]) {
    const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    for (const [key, value] of Object.entries({ cx: 32, cy: 32, r, class: name, ...extra })) circle.setAttribute(key, String(value));
    svg.append(circle);
  }
  // starts empty and fills to today's progress (the transition is in focus.css)
  const fill = svg.lastElementChild;
  const target = fill.getAttribute("stroke-dashoffset");
  fill.setAttribute("stroke-dashoffset", String(length));
  requestAnimationFrame(() => requestAnimationFrame(() => fill.setAttribute("stroke-dashoffset", target)));
  return svg;
}

export function drawTodaySteps(box, dashboard) {
  if (!box || !dashboard) return;
  const today = todayKey();
  const wroteToday = (dashboard.recent_entries || []).some((e) => todayKey(new Date(e.occurred_at)) === today);
  const steps = [
    { key: "checkin", href: "/mood", done: Boolean(dashboard.today && dashboard.today.done) },
    { key: "write", href: "/journal", done: wroteToday },
    { key: "breathe", href: "/activities#breathe", done: breathedToday() },
  ];
  const done = steps.filter((s) => s.done).length;
  const next = steps.find((s) => !s.done);

  const list = el(
    "ol",
    { class: "plain-list today-list" },
    steps.map((s) =>
      el("li", {}, [
        el("a", { class: `today-step${s.done ? " is-done" : ""}${s === next ? " is-next" : ""}`, href: s.href }, [
          el("span", { class: "today-check", "aria-hidden": "true", text: s.done ? "✓" : "" }),
          el("span", { text: t(`dashboard.today.${s.key}`) }),
          s.done && el("span", { class: "sr-only", text: t("dashboard.today.doneLabel") }),
        ]),
      ]),
    ),
  );

  const ringBox = el("div", { class: "today-ring-box" }, [ring(done, steps.length), el("span", { class: "today-count", text: `${done}/${steps.length}` })]);
  box.replaceChildren(
    el("div", { class: "today-head" }, [
      ringBox,
      el("div", {}, [
        el("h2", { id: "today-title", text: t("dashboard.today.title") }),
        el("p", { class: "muted", text: done === steps.length ? t("dashboard.today.allDone") : t("dashboard.today.next") }),
      ]),
    ]),
    list,
  );
  box.classList.toggle("is-complete", done === steps.length);
}
