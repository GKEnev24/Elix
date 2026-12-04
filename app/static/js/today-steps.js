// "Today: 3 small steps" on the dashboard: a short, finishable list with a progress
// ring, so there is always one clear next thing to do. Nothing new is stored on the
// server: the check-in comes from the dashboard data, the other two steps from this
// browser (set when the day is saved on Activities or a breathing round is finished).

import { el } from "./dom.js";
import { t } from "./i18n.js";

const BREATH_KEY = "elix_breathed";
const DAY_KEY = "elix_day_logged";

function todayKey(date = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function mark(key) {
  try {
    localStorage.setItem(key, todayKey());
  } catch {
    /* without storage the step just stays open */
  }
}

function doneToday(key) {
  try {
    return localStorage.getItem(key) === todayKey();
  } catch {
    return false;
  }
}

export const markBreathed = () => mark(BREATH_KEY);
export const markDayLogged = () => mark(DAY_KEY);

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
  const steps = [
    { key: "checkin", href: "/mood", done: Boolean(dashboard.today && dashboard.today.done) },
    { key: "day", href: "/activities", done: doneToday(DAY_KEY) },
    { key: "breathe", href: "/activities#breathe", done: doneToday(BREATH_KEY) },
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
