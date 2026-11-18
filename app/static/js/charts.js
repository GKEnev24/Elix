// Chart.js with the app's look. Chart.js itself is loaded by the pages that
// draw charts (static/vendor/chart.umd.js), so `Chart` is a global here.

import { emotionColor, emotionName } from "./emotions.js";

function token(name) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

// "#5b55d6" + 0.18 -> "rgba(91, 85, 214, 0.18)"; canvas has no color-mix()
function alpha(hex, amount) {
  const value = hex.replace("#", "");
  if (value.length !== 6) return hex;
  const [r, g, b] = [0, 2, 4].map((i) => parseInt(value.slice(i, i + 2), 16));
  return `rgba(${r}, ${g}, ${b}, ${amount})`;
}

function reducedMotion() {
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function baseOptions(extra = {}) {
  const ink = token("--ink-soft");
  const line = token("--line");
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: reducedMotion() ? false : { duration: 600 },
    plugins: {
      legend: { labels: { color: ink, usePointStyle: true, boxHeight: 8 } },
      tooltip: {
        backgroundColor: token("--surface-solid"),
        titleColor: token("--ink"),
        bodyColor: ink,
        borderColor: line,
        borderWidth: 1,
        padding: 10,
        cornerRadius: 12,
      },
      ...extra.plugins,
    },
    scales: extra.scales,
  };
}

function axes({ min, max, step } = {}) {
  const muted = token("--muted");
  const line = token("--line");
  return {
    x: { ticks: { color: muted }, grid: { display: false }, border: { color: line } },
    y: {
      min,
      max,
      ticks: { color: muted, stepSize: step },
      grid: { color: line },
      border: { display: false },
    },
  };
}

const charts = new Set();

function make(canvas, config) {
  if (typeof Chart === "undefined") return null;
  const existing = Chart.getChart(canvas);
  if (existing) {
    charts.delete(existing);
    existing.destroy();
  }
  const chart = new Chart(canvas, config());
  chart.$rebuild = config;
  charts.add(chart);
  return chart;
}

// mood over time: points = [{ label, value }]
export function lineChart(canvas, points, { label, min, max, step } = {}) {
  return make(canvas, () => ({
    type: "line",
    data: {
      labels: points.map((p) => p.label),
      datasets: [
        {
          label,
          data: points.map((p) => p.value),
          borderColor: token("--accent"),
          backgroundColor: alpha(token("--accent"), 0.18),
          pointBackgroundColor: token("--accent"),
          fill: true,
          tension: 0.35,
          spanGaps: true,
        },
      ],
    },
    options: baseOptions({ plugins: { legend: { display: false } }, scales: axes({ min, max, step }) }),
  }));
}

// one bar per emotion: items = [{ key, count }]
export function emotionBarChart(canvas, items, { label } = {}) {
  return make(canvas, () => ({
    type: "bar",
    data: {
      labels: items.map((i) => emotionName(i.key)),
      datasets: [
        {
          label,
          data: items.map((i) => i.count),
          backgroundColor: items.map((i) => emotionColor(i.key)),
          borderRadius: 10,
        },
      ],
    },
    options: baseOptions({ plugins: { legend: { display: false } }, scales: axes({ min: 0 }) }),
  }));
}

// share of each emotion: items = [{ key, count }]
export function emotionDoughnut(canvas, items) {
  return make(canvas, () => ({
    type: "doughnut",
    data: {
      labels: items.map((i) => emotionName(i.key)),
      datasets: [
        {
          data: items.map((i) => i.count),
          backgroundColor: items.map((i) => emotionColor(i.key)),
          borderColor: token("--surface-solid"),
          borderWidth: 2,
        },
      ],
    },
    options: { ...baseOptions({ plugins: { legend: { position: "bottom" } } }), cutout: "62%" },
  }));
}

// two series side by side: groups = [{ label, values }]
export function compareBarChart(canvas, labels, groups, { min, max } = {}) {
  return make(canvas, () => {
    const colors = [token("--accent"), token("--emo-calm")];
    return {
      type: "bar",
      data: {
        labels,
        datasets: groups.map((group, index) => ({
          label: group.label,
          data: group.values,
          backgroundColor: colors[index % colors.length],
          borderRadius: 8,
        })),
      },
      options: baseOptions({ scales: axes({ min, max }) }),
    };
  });
}

// colours come from the theme, so charts are redrawn when it changes
export function refreshCharts() {
  for (const chart of [...charts]) {
    const canvas = chart.canvas;
    const config = chart.$rebuild;
    if (!canvas || !canvas.isConnected) {
      charts.delete(chart);
      continue;
    }
    make(canvas, config);
  }
}

document.addEventListener("elix:theme", refreshCharts);
