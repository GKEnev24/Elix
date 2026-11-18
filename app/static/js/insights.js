// Insight cards: "X goes together with Y", how many days it is based on,
// a confidence label, and a two-bar evidence chart when both groups exist.

import { el } from "./dom.js";
import { formatNumber, t } from "./i18n.js";

function evidence(ev) {
  if (!ev || !ev.with || !ev.without || ev.with.avg_mood == null || ev.without.avg_mood == null) return null;
  const bar = (group, label) => {
    const value = Number(group.avg_mood);
    const fill = el("span", { class: "bar-fill" });
    fill.style.width = `${Math.max(4, Math.min(100, ((value - 1) / 4) * 100))}%`;
    return el("li", { class: "evidence-row" }, [
      el("span", { class: "small", text: `${label} · ${t("stats.insights.days", { count: group.count })}` }),
      el("span", { class: "bar", "aria-hidden": "true" }, [fill]),
      el("span", { class: "small strong", text: formatNumber(value) }),
    ]);
  };
  return el("ul", { class: "plain-list evidence", "aria-label": t("stats.insights.evidence") }, [
    bar(ev.with, ev.label_with || t("stats.insights.with")),
    bar(ev.without, ev.label_without || t("stats.insights.without")),
  ]);
}

export function insightCard(item) {
  const level = ["low", "ok", "good"].includes(item.confidence) ? item.confidence : "low";
  return el("li", { class: "card insight stack-tight" }, [
    el("p", { class: "insight-text", text: item.text }),
    el("div", { class: "row small muted" }, [
      el("span", { text: t("stats.insights.basedOn", { count: item.days || 0 }) }),
      el("span", { class: `chip confidence confidence-${level}`, text: t(`stats.insights.confidence.${level}`) }),
    ]),
    evidence(item.evidence),
  ]);
}

// data: { items: [...], days_needed } or null
export function insightList(data) {
  const items = (data && data.items) || [];
  if (!items.length) {
    return el("div", { class: "state" }, [
      el("p", { class: "strong", text: t("stats.insights.emptyTitle") }),
      el("p", { class: "muted", text: t("stats.insights.emptyText", { count: (data && data.days_needed) || 7 }) }),
    ]);
  }
  return el("ul", { class: "plain-list stack insights" }, items.map(insightCard));
}
