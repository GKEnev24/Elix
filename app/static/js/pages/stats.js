// Statistics: overview numbers, Chart.js charts, week comparison, factor-mood
// associations, progress report text and the PDF export link.

import { countUp } from "../motion.js";
import { api } from "../api.js";
import { compareBarChart, emotionBarChart, emotionDoughnut, lineChart } from "../charts.js";
import { clear, el, showEmpty, showError } from "../dom.js";
import { emotionName, setCustomEmotions } from "../emotions.js";
import { insightList } from "../insights.js";
import { formatDate, formatNumber, pageData, t } from "../i18n.js";

const $ = (id) => document.getElementById(id);
let period = pageData().period || "week";

const five = (score) => (score === null || score === undefined ? null : Math.round((score + 3) * 10) / 10);
const shortDate = (value) => formatDate(value, { day: "numeric", month: "short" });

function describe(canvas, pairs) {
  canvas.setAttribute("aria-label", pairs.map(([label, value]) => `${label}: ${value}`).join(", "));
}

// an average mood of 1..5 as a simple weather word
function drawWeather(o) {
  const node = $("weather");
  if (!node) return;
  const five = o.avg_mood === null || o.avg_mood === undefined ? null : o.avg_mood + 3;
  const sky = five === null ? "none" : five >= 4 ? "sunny" : five >= 3 ? "partly" : five >= 2 ? "cloudy" : "rainy";
  node.querySelector(".weather-icon").className = `weather-icon weather-${sky}`;
  node.querySelector("strong").textContent = t(`stats.weather.${sky}`);
}

function drawKpis(o) {
  const item = (label, value) => {
    const dd = el("dd", { text: value });
    countUp(dd);
    return el("div", { class: "card kpi" }, [el("dt", { text: label }), dd]);
  };
  clear($("kpis")).append(
    item(t("stats.cards.checkins"), String(o.checkin_count)),
    item(t("stats.cards.entries"), String(o.entry_count)),
    item(t("stats.cards.average"), o.avg_mood === null ? "–" : t("dashboard.summary.outOf", { value: formatNumber(five(o.avg_mood)) })),
    item(t("stats.cards.streak"), t("stats.streakValue", { n: o.streak_days })),
  );
  $("progress").textContent =
    o.checkin_count + o.entry_count === 0
      ? t("stats.progressEmpty")
      : t("stats.progressText", {
          checkins: o.checkin_count,
          entries: o.entry_count,
          emotion: o.top_emotions.length ? emotionName(o.top_emotions[0].key) : "–",
        });
}

function drawCorrelations(items) {
  const list = clear($("correlations"));
  if (!items.length) {
    list.append(el("li", { class: "muted", text: t("activities.relation.note") }));
    return;
  }
  list.append(
    ...items.map((c) => {
      const text =
        c.r === null
          ? t("stats.fewDays", { days: c.days })
          : [t(`stats.strength.${c.strength}`), c.direction !== "none" ? t(`stats.direction.${c.direction}`) : ""].filter(Boolean).join(", ");
      return el("li", { class: "corr-row" }, [
        el("span", { class: "strong", text: t(`emotions.factor.${c.factor}`) }),
        el("span", { class: `corr-meter corr-${c.strength}`, "aria-hidden": "true" }, [
          el("i", { style: { width: `${Math.round(Math.abs(c.r || 0) * 100)}%` }, class: c.direction === "negative" ? "neg" : "" }),
        ]),
        el("span", { class: "small muted", text }),
      ]);
    }),
  );
}

async function load(given = null) {
  for (const button of document.querySelectorAll("[data-period]")) {
    button.setAttribute("aria-pressed", String(button.dataset.period === period));
  }
  $("export").href = `/api/reports/progress.pdf?period=${period === "month" ? "month" : "week"}`;
  clear($("stats-state"));
  $("stats").hidden = false;

  let overview;
  let distribution;
  let trend;
  let weeks;
  let correlations;
  try {
    [overview, distribution, trend, weeks, correlations] = given
      ? [given.overview, given.distribution, given.trend, given.compare_weeks, given.correlations]
      : await Promise.all([
      api.get("/stats/overview", { period }),
      api.get("/stats/distribution", { period }),
      api.get("/stats/trend", { period }),
      api.get("/stats/compare-weeks"),
      api.get("/stats/correlations", { period: period === "day" ? "week" : period }),
    ]);
  } catch (error) {
    $("stats").hidden = true;
    showError($("stats-state"), error.message || t("stats.loadError"), load);
    return;
  }

  if (overview.checkin_count + overview.entry_count === 0 && weeks.previous.entry_count === 0) {
    $("stats").hidden = true;
    showEmpty($("stats-state"), { title: t("stats.emptyTitle"), text: t("stats.emptyText"), action: { href: "/mood", label: t("common.nav.mood") } });
    return;
  }

  drawKpis(overview);
  drawWeather(overview);

  const points = trend.points.map((p) => ({ label: shortDate(p.start), value: five(p.avg_mood) }));
  describe($("trend-chart"), points.filter((p) => p.value !== null).map((p) => [p.label, formatNumber(p.value)]));
  lineChart($("trend-chart"), points, { label: t("stats.trend"), min: 1, max: 5, step: 1 });

  const top = overview.top_emotions.slice(0, 8);
  describe($("top-chart"), top.map((e) => [emotionName(e.key), e.count]));
  emotionBarChart($("top-chart"), top, { label: t("stats.topEmotions") });

  const moods = [1, 2, 3, 4, 5].map((m) => distribution.moods[m] || distribution.moods[String(m)] || 0);
  const moodLabels = [1, 2, 3, 4, 5].map((m) => t(`dashboard.moodLabel.${m}`));
  describe($("dist-chart"), moodLabels.map((label, i) => [label, moods[i]]));
  compareBarChart($("dist-chart"), moodLabels, [{ label: t("stats.distribution"), values: moods }], { min: 0 });

  describe($("share-chart"), distribution.emotions.map((e) => [emotionName(e.key), e.count]));
  emotionDoughnut($("share-chart"), distribution.emotions.slice(0, 10));

  const delta = weeks.mood_delta;
  $("weeks-delta").textContent =
    delta === null ? t("stats.delta.none") : Math.abs(delta) < 0.05 ? t("stats.delta.same") : t(delta > 0 ? "stats.delta.up" : "stats.delta.down", { value: formatNumber(Math.abs(delta)) });
  const weekLabels = [t("stats.cards.entries"), t("stats.cards.average")];
  const weekValues = (w) => [w.entry_count, five(w.avg_mood) || 0];
  describe($("weeks-chart"), [
    [t("stats.thisWeek"), weekValues(weeks.current).join(" / ")],
    [t("stats.lastWeek"), weekValues(weeks.previous).join(" / ")],
  ]);
  compareBarChart($("weeks-chart"), weekLabels, [
    { label: t("stats.thisWeek"), values: weekValues(weeks.current) },
    { label: t("stats.lastWeek"), values: weekValues(weeks.previous) },
  ], { min: 0 });

  drawCorrelations(correlations.items);
}

for (const button of document.querySelectorAll("[data-period]")) {
  button.addEventListener("click", (event) => {
    event.preventDefault();
    period = button.dataset.period;
    history.replaceState(null, "", `?period=${period}`);
    load();
  });
}

(pageData().emotions ? Promise.resolve(pageData().emotions) : api.get("/emotions"))
  .then((list) => setCustomEmotions(list.items.filter((e) => !e.is_builtin)))
  .catch(() => {})
  .finally(() => load(pageData().overview ? pageData() : null));

// insights: with the page, or asked for once
if (!("insights" in pageData())) {
  api
    .get("/insights")
    .then((data) => clear(document.getElementById("insight-list")).append(insightList(data)))
    .catch(() => clear(document.getElementById("insight-list")).append(insightList(null)));
}
