// Dashboard: greeting, daily check-in, mood overview, summaries, trend, recent entries.

import { countUp } from "../motion.js";
import { drawTodaySteps } from "../today-steps.js";
import { api } from "../api.js";
import { clear, crisisCard, el, showEmpty, showError, toast } from "../dom.js";
import { EMOTION_KEYS, emotionChip, emotionColor, emotionFace, emotionName } from "../emotions.js";
import { formatDate, formatDateTime, formatNumber, pageData, t } from "../i18n.js";
import { insightList } from "../insights.js";
import { startTour } from "../onboarding.js";
import { streakText } from "../quick-checkin.js";

const $ = (id) => document.getElementById(id);
const SVG = "http://www.w3.org/2000/svg";

// a mood score runs from -2 to 2; people read it more easily as 1 to 5
const toFive = (score) => score + 3;
const moodWord = (five) => t(`dashboard.moodLabel.${Math.max(1, Math.min(5, Math.round(five)))}`);

// the face shown on each of the five mood buttons
const MOOD_FACE = { 1: "sadness", 2: "disappointment", 3: "confusion", 4: "calm", 5: "joy" };

function renderCheckin(today) {
  const box = clear($("checkin"));

  if (today.done && today.entry) {
    box.append(
      el("div", { class: "stack" }, [
        el("div", { class: "row" }, [
          emotionFace(MOOD_FACE[today.entry.mood], 44),
          el("div", {}, [
            el("p", { class: "strong", text: moodWord(today.entry.mood) }),
            el("p", { class: "muted", text: t("dashboard.checkin.done") }),
          ]),
        ]),
        today.entry.crisis && crisisCard(),
        el("div", {}, [
          el("a", { class: "btn btn-secondary btn-small", href: "/mood", text: t("dashboard.checkin.more") }),
        ]),
      ]),
    );
    return;
  }

  let mood = null;
  const chosen = new Set();

  const save = el("button", { type: "button", class: "btn", text: t("dashboard.checkin.save"), disabled: true });
  const emotionsBox = el("div", { class: "stack-tight", hidden: true });
  const update = () => {
    save.disabled = mood === null || chosen.size === 0;
  };

  const moodButtons = [1, 2, 3, 4, 5].map((value) => {
    const button = el("button", { type: "button", class: "moodbtn", "aria-pressed": "false" }, [
      emotionFace(MOOD_FACE[value], 40),
      el("span", { text: t(`dashboard.moodLabel.${value}`) }),
    ]);
    button.addEventListener("click", () => {
      mood = value;
      for (const other of moodButtons) other.setAttribute("aria-pressed", String(other === button));
      emotionsBox.hidden = false;
      update();
    });
    return button;
  });

  const chips = EMOTION_KEYS.map((key) => {
    const chip = el("button", { type: "button", class: "chip chip-emotion", "aria-pressed": "false", text: emotionName(key) });
    chip.style.setProperty("--emo", emotionColor(key));
    chip.addEventListener("click", () => {
      if (chosen.has(key)) chosen.delete(key);
      else if (chosen.size < 3) chosen.add(key);
      chip.setAttribute("aria-pressed", String(chosen.has(key)));
      update();
    });
    return chip;
  });

  save.addEventListener("click", async () => {
    save.disabled = true;
    try {
      const entry = await api.post("/moods", {
        mood,
        emotions: [...chosen].map((key) => ({ key, intensity: 3 })),
      });
      toast(t("dashboard.checkin.saved"), "success");
      renderCheckin({ done: true, entry });
      load({ quiet: true });
    } catch (error) {
      toast(error.message || t("dashboard.checkin.error"), "error");
      update();
    }
  });

  emotionsBox.append(
    el("p", { class: "label", id: "checkin-emotions", text: t("dashboard.checkin.emotions") }),
    el("div", { class: "chips", role: "group", "aria-labelledby": "checkin-emotions" }, chips),
    el("div", {}, [save]),
  );

  box.append(
    el("div", { class: "stack" }, [
      el("p", { class: "muted", text: t("dashboard.checkin.text") }),
      el("div", { class: "moodrow", role: "group", "aria-label": t("dashboard.checkin.moodGroup") }, moodButtons),
      emotionsBox,
    ]),
  );
}

function renderCurrent(emotions) {
  const box = clear($("current"));
  if (!emotions.length) {
    box.append(el("p", { class: "muted", text: t("dashboard.current.none") }));
    return;
  }
  box.append(
    el(
      "ul",
      { class: "tiles plain-list" },
      emotions.map((e, index) => {
        const tile = el("li", { class: "tile animate-pop", title: t("emotions.intensity", { value: e.intensity }) }, [
          el("span", { class: "animate-bob" }, [emotionFace(e.key, 36)]),
          el("span", { class: "strong", text: emotionName(e.key) }),
          el("span", { class: "sr-only", text: t("emotions.intensity", { value: e.intensity }) }),
        ]);
        tile.style.setProperty("--emo", emotionColor(e.key));
        tile.style.animationDelay = `${index * 80}ms`;
        return tile;
      }),
    ),
  );
}

function renderSummary(target, data) {
  const box = clear($(target));
  const hasMood = data.avg_mood !== null && data.avg_mood !== undefined;
  box.append(
    el("dl", { class: "stats" }, [
      el("div", {}, [
        el("dt", { text: t("dashboard.summary.average") }),
        el("dd", {
          text: hasMood
            ? `${moodWord(toFive(data.avg_mood))} · ${t("dashboard.summary.outOf", { value: formatNumber(toFive(data.avg_mood)) })}`
            : t("dashboard.summary.noData"),
        }),
      ]),
      el("div", {}, [
        el("dt", { text: t("dashboard.summary.entries") }),
        el("dd", { text: String(data.checkin_count) }),
      ]),
    ]),
    data.top_emotions.length > 0 &&
      el(
        "div",
        { class: "chips" },
        data.top_emotions.map((e) => emotionChip(e.key)),
      ),
  );
}

// a small line chart drawn as SVG; the same numbers are given as text for screen readers
function renderTrend(points) {
  const box = clear($("trend"));
  const filled = points.filter((p) => p.avg_mood !== null && p.avg_mood !== undefined);
  if (filled.length < 2) {
    box.append(el("p", { class: "muted", text: t("dashboard.trend.empty") }));
    return;
  }

  const width = 600;
  const height = 160;
  const pad = 14;
  const x = (index) => pad + (index * (width - 2 * pad)) / (points.length - 1);
  const y = (score) => pad + ((2 - score) * (height - 2 * pad)) / 4;

  const svg = document.createElementNS(SVG, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("class", "trendchart");
  svg.setAttribute("role", "img");
  svg.setAttribute(
    "aria-label",
    t("dashboard.trend.alt", {
      values: filled
        .map((p) => `${formatDate(p.start, { day: "numeric", month: "short" })} ${formatNumber(toFive(p.avg_mood))}`)
        .join(", "),
    }),
  );

  const middle = document.createElementNS(SVG, "line");
  middle.setAttribute("x1", pad);
  middle.setAttribute("x2", width - pad);
  middle.setAttribute("y1", y(0));
  middle.setAttribute("y2", y(0));
  middle.setAttribute("class", "trend-mid");
  svg.append(middle);

  const coords = points
    .map((p, index) => (p.avg_mood === null || p.avg_mood === undefined ? null : [x(index), y(p.avg_mood)]))
    .filter(Boolean);

  const line = document.createElementNS(SVG, "polyline");
  line.setAttribute("points", coords.map((c) => c.join(",")).join(" "));
  line.setAttribute("class", "trend-line");
  svg.append(line);

  for (const [cx, cy] of coords) {
    const dot = document.createElementNS(SVG, "circle");
    dot.setAttribute("cx", cx);
    dot.setAttribute("cy", cy);
    dot.setAttribute("r", 4.5);
    dot.setAttribute("class", "trend-dot");
    svg.append(dot);
  }

  box.append(
    svg,
    el("div", { class: "row row-between muted small" }, [
      el("span", { text: formatDate(points[0].start, { day: "numeric", month: "short" }) }),
      el("span", { text: formatDate(points[points.length - 1].start, { day: "numeric", month: "short" }) }),
    ]),
  );
}

function renderRecent(entries) {
  const box = $("recent");
  if (!entries.length) {
    showEmpty(box, {
      title: t("dashboard.recent.emptyTitle"),
      text: t("dashboard.recent.emptyText"),
      action: { href: "/journal", label: t("dashboard.recent.write") },
    });
    return;
  }
  clear(box).append(
    el(
      "ul",
      { class: "entrylist plain-list" },
      entries.map((entry) =>
        el("li", {}, [
          el("a", { class: "entry hover-lift", href: `/journal/${encodeURIComponent(entry.id)}` }, [
            el("span", { class: "muted small", text: formatDateTime(entry.occurred_at) }),
            el("span", { class: "strong", "data-translate": true, text: entry.title || t("dashboard.recent.untitled") }),
            el("span", { class: "muted clamp", "data-translate": true, text: entry.excerpt }),
            entry.emotions.length > 0 &&
              el(
                "span",
                { class: "chips" },
                entry.emotions.slice(0, 3).map((e) => emotionChip(e.key, e.intensity)),
              ),
          ]),
        ]),
      ),
    ),
  );
}

async function load({ quiet = false } = {}) {
  let data;
  try {
    data = await api.get("/dashboard");
  } catch (error) {
    if (quiet) return;
    $("dashboard").hidden = true;
    showError($("dashboard-error"), error.message || t("dashboard.loadError"), () => {
      clear($("dashboard-error"));
      $("dashboard").hidden = false;
      load();
    });
    return;
  }

  $("greeting").textContent = t(`dashboard.greeting.${data.greeting}`, { name: data.display_name });
  $("motivation").textContent = data.motivation;
  if (!quiet) renderCheckin(data.today);
  renderCurrent(data.current_mood);
  renderSummary("week", data.week);
  renderSummary("month", data.month);
  renderTrend(data.trend);
  renderRecent(data.recent_entries);
  $("streak").textContent = streakText(data.streak_days);

}

// insights come with the page when the server has them; otherwise ask once
async function loadInsights() {
  try {
    const data = await api.get("/insights");
    clear($("insights")).append(insightList(data));
    $("insights").closest("section").hidden = false;
  } catch {
    /* no insights yet: the card stays hidden */
  }
}
if (!("insights" in pageData())) loadInsights();

// a check-in from the floating button redraws the page
document.addEventListener("elix:checkin", () => load());

// The server already drew the page; only the check-in needs a script.
// Without page data (an older server) everything is fetched and drawn here.
const initial = pageData().dashboard;
if (initial) {
  if (!initial.today.done) renderCheckin(initial.today);
  startTour();
} else {
  load().then(() => startTour());
}

drawTodaySteps(document.getElementById("today-steps"), pageData().dashboard);
document.querySelectorAll("#week dd, #month dd, #streak").forEach((node) => countUp(node));
