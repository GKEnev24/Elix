// Mood Map: interactive SVG emotion wheel, frequencies, changes, trend, triggers,
// weekdays, activity links, and the entries for a chosen emotion.

import { api } from "../api.js";
import { openShareCard } from "../share-card.js";
import { lineChart } from "../charts.js";
import { clear, el, showEmpty, showError, showLoading } from "../dom.js";
import { emotionColor, emotionFace, emotionName, setCustomEmotions, triggerName } from "../emotions.js";
import { formatDate, formatDateTime, formatNumber, pageData, t } from "../i18n.js";

const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";
let period = pageData().period || new URLSearchParams(location.search).get("period") || "month";
let selected = null;
let data = null;

const svgEl = (tag, attrs = {}) => {
  const node = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
};

function arcPath(cx, cy, r0, r1, a0, a1) {
  const p = (r, a) => [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  const large = a1 - a0 > Math.PI ? 1 : 0;
  const [x0, y0] = p(r1, a0);
  const [x1, y1] = p(r1, a1);
  const [x2, y2] = p(r0, a1);
  const [x3, y3] = p(r0, a0);
  return `M${x0} ${y0} A${r1} ${r1} 0 ${large} 1 ${x1} ${y1} L${x2} ${y2} A${r0} ${r0} 0 ${large} 0 ${x3} ${y3} Z`;
}

// Each slice's angle follows its share; its length follows the average intensity.
function drawWheel(slices) {
  const size = 320;
  const c = size / 2;
  const inner = 58;
  const svg = svgEl("svg", { viewBox: `0 0 ${size} ${size}`, class: "wheel", role: "group" });
  svg.setAttribute("aria-label", t("moodmap.wheelAlt", { list: slices.map((s) => `${emotionName(s.key)} ${s.count}`).join(", ") }));

  // soft rings for intensity 1..5
  for (let level = 1; level <= 5; level += 1) {
    svg.append(svgEl("circle", { cx: c, cy: c, r: inner + (level * (c - inner - 8)) / 5, class: "wheel-ring" }));
  }

  let angle = -Math.PI / 2;
  const total = slices.reduce((sum, s) => sum + s.share, 0) || 1;
  const gap = slices.length > 1 ? 0.025 : 0;
  slices.forEach((s, index) => {
    const sweep = (s.share / total) * Math.PI * 2;
    const outer = inner + 14 + ((c - inner - 22) * Math.min(5, s.avg_intensity)) / 5;
    const path = svgEl("path", {
      d: arcPath(c, c, inner, outer, angle + gap / 2, angle + Math.max(sweep - gap / 2, gap)),
      fill: s.color || emotionColor(s.key),
      class: "wheel-slice",
      tabindex: "0",
      role: "button",
      "aria-pressed": String(selected === s.key),
      "aria-label": t("moodmap.sliceLabel", { name: emotionName(s.key), count: s.count, intensity: formatNumber(s.avg_intensity) }),
      "data-key": s.key,
    });
    path.style.animationDelay = `${index * 60}ms`;
    const title = svgEl("title");
    title.textContent = path.getAttribute("aria-label");
    path.append(title);
    path.addEventListener("click", () => choose(s.key));
    path.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        choose(s.key);
      }
    });
    svg.append(path);
    angle += sweep;
  });

  const middle = svgEl("text", { x: c, y: c + 5, class: "wheel-center", "text-anchor": "middle" });
  middle.textContent = t("moodmap.center", { count: data.entry_count });
  svg.append(middle);

  clear($("wheel")).append(svg);
}

function drawFrequency(slices) {
  clear($("frequency")).append(
    ...slices.map((s) => {
      const button = el("button", { type: "button", class: "freq-row", "aria-pressed": String(selected === s.key), "data-key": s.key }, [
        emotionFace(s.key, 28),
        el("span", { class: "freq-name", text: emotionName(s.key) }),
        el("span", { class: "freq-bar", "aria-hidden": "true" }, [el("i", { style: { width: `${Math.round(s.share * 100)}%`, background: s.color || emotionColor(s.key) } })]),
        el("span", { class: "freq-count", text: String(s.count) }),
      ]);
      button.addEventListener("click", () => choose(s.key));
      return el("li", {}, [button]);
    }),
  );
}

function markSelected() {
  for (const node of document.querySelectorAll("[data-key]")) {
    node.setAttribute("aria-pressed", String(node.dataset.key === selected));
  }
}

async function choose(key) {
  selected = selected === key ? null : key;
  markSelected();
  const box = $("emotion-entries");
  if (!selected) {
    box.hidden = true;
    return;
  }
  box.hidden = false;
  showLoading(box);
  try {
    const result = await api.get(`/moodmap/emotion/${encodeURIComponent(key)}`, { period });
    clear(box).append(
      el("div", { class: "row" }, [
        emotionFace(key, 36),
        el("div", {}, [
          el("h2", { text: t("moodmap.entries", { name: emotionName(key) }) }),
          el("p", { class: "small muted", text: t("moodmap.entriesSummary", { count: result.count, intensity: formatNumber(result.avg_intensity) }) }),
        ]),
      ]),
      el(
        "ul",
        { class: "entrylist plain-list" },
        result.items.map((item) => {
          const body = [
            el("span", { class: "small muted", text: `${t(`moodmap.kind.${item.kind}`)} · ${formatDateTime(item.occurred_at)} · ${t("emotions.intensity", { value: item.intensity })}` }),
            item.title && el("span", { class: "strong", text: item.title }),
            item.excerpt && el("span", { class: "muted clamp", text: item.excerpt }),
          ];
          return el("li", {}, [
            item.kind === "journal"
              ? el("a", { class: "entry hover-lift", href: `/journal/${encodeURIComponent(item.id)}` }, body)
              : el("div", { class: "entry" }, body),
          ]);
        }),
      ),
    );
  } catch (error) {
    showError(box, error.message, () => choose(key));
  }
}

function drawChanges(changes) {
  const list = clear($("changes"));
  const moved = changes.filter((c) => c.delta !== 0).slice(0, 6);
  if (!moved.length) {
    list.append(el("li", { class: "muted", text: t("moodmap.same") }));
    return;
  }
  list.append(
    ...moved.map((c) =>
      el("li", { class: "row" }, [
        emotionFace(c.key, 24),
        el("span", { class: "grow", text: emotionName(c.key) }),
        el("span", { class: `delta ${c.delta > 0 ? "delta-up" : "delta-down"}`, text: c.delta > 0 ? t("moodmap.more", { n: c.delta }) : t("moodmap.less", { n: Math.abs(c.delta) }) }),
      ]),
    ),
  );
}

function drawTrend(points) {
  const canvas = $("trend-chart");
  const filled = points.filter((p) => p.avg_mood !== null);
  canvas.setAttribute("aria-label", filled.map((p) => `${formatDate(p.start, { day: "numeric", month: "short" })}: ${formatNumber(p.avg_mood + 3)}`).join(", "));
  lineChart(
    canvas,
    points.map((p) => ({ label: formatDate(p.start, { day: "numeric", month: "short" }), value: p.avg_mood === null ? null : Math.round((p.avg_mood + 3) * 10) / 10 })),
    { label: t("stats.trend"), min: 1, max: 5, step: 1 },
  );
}

function drawTriggers(triggers) {
  const list = clear($("triggers"));
  if (!triggers.length) {
    list.append(el("li", { class: "muted", text: t("common.state.empty") }));
    return;
  }
  list.append(
    ...triggers.map((tr) =>
      el("li", { class: "row row-between" }, [
        el("span", { class: "chip chip-tone", text: triggerName(tr.key) }),
        el("span", { class: "small muted", text: t("moodmap.triggerMood", { count: tr.count, mood: formatNumber(tr.avg_mood + 3) }) }),
      ]),
    ),
  );
}

function drawWeekdays(days) {
  const names = window.I18N.moodmap.weekdayNames;
  const list = clear($("weekdays"));
  const byDay = new Map(days.map((d) => [d.weekday, d]));
  for (let i = 0; i < 7; i += 1) {
    const d = byDay.get(i);
    const five = d && d.count ? d.avg_mood + 3 : null;
    list.append(
      el("li", { class: "bar-row" }, [
        el("span", { class: "bar-label", text: names[i] }),
        el("span", { class: "bar", "aria-hidden": "true" }, [el("i", { style: { width: five ? `${(five / 5) * 100}%` : "0" } })]),
        el("span", { class: "bar-value", text: five ? formatNumber(five) : "–" }),
      ]),
    );
  }
}

function drawLinks(links) {
  const list = clear($("links"));
  if (!links.length) {
    list.append(el("li", { class: "muted", text: t("activities.relation.note") }));
    return;
  }
  list.append(
    ...links.map((link) =>
      el("li", { class: "row" }, [
        emotionFace(link.emotion, 24),
        el("span", {
          text: t(`moodmap.link.${link.note}`, { factor: t(`emotions.factor.${link.factor}`), emotion: emotionName(link.emotion), days: link.days }),
        }),
      ]),
    ),
  );
}

async function load(given = null) {
  for (const button of document.querySelectorAll("[data-period]")) {
    button.setAttribute("aria-pressed", String(button.dataset.period === period));
  }
  clear($("map-state"));
  $("map").hidden = false;
  try {
    data = given || (await api.get("/moodmap", { period }));
  } catch (error) {
    $("map").hidden = true;
    showError($("map-state"), error.message || t("moodmap.loadError"), load);
    return;
  }
  $("share").hidden = !data.wheel.length;
  if (!data.wheel.length) {
    $("map").hidden = true;
    showEmpty($("map-state"), { title: t("moodmap.emptyTitle"), text: t("moodmap.emptyText"), action: { href: "/mood", label: t("common.nav.mood") } });
    return;
  }
  const slices = [...data.wheel].sort((a, b) => b.count - a.count);
  if (selected && !slices.some((s) => s.key === selected)) selected = null;
  drawWheel(slices);
  drawFrequency(slices);
  drawChanges(data.changes);
  drawTrend(data.trend);
  drawTriggers(data.triggers);
  drawWeekdays(data.by_weekday);
  drawLinks(data.activity_links);
  if (selected) {
    const key = selected;
    selected = null;
    choose(key);
  } else {
    $("emotion-entries").hidden = true;
  }
}

for (const button of document.querySelectorAll("[data-period]")) {
  button.addEventListener("click", (event) => {
    event.preventDefault();
    period = button.dataset.period;
    history.replaceState(null, "", `?period=${period}`);
    load();
  });
}

$("share").addEventListener("click", () => data && openShareCard(data, period));

// the map is already on the page; the script redraws it in place (same size)
// so the wheel and the list react to clicks, and draws the chart
(pageData().emotions ? Promise.resolve(pageData().emotions) : api.get("/emotions"))
  .then((list) => setCustomEmotions(list.items.filter((e) => !e.is_builtin)))
  .catch(() => {})
  .finally(() => load(pageData().moodmap || null));
