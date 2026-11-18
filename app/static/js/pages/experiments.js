// Experiments: accept a small suggestion, tick off the days, read the result.
// The result compares days with and without the change; it never says "causes".

import { api } from "../api.js";
import { busy, clear, confirmDialog, el, showError, toast } from "../dom.js";
import { formatDate, formatNumber, pageData, t } from "../i18n.js";

const $ = (id) => document.getElementById(id);
const short = (d) => formatDate(d, { day: "numeric", month: "short" });

function resultCard(r) {
  const group = (label, g) =>
    el("div", {}, [
      el("dt", { text: label }),
      el("dd", {}, [
        g.avg_mood != null ? formatNumber(g.avg_mood) : "–",
        el("span", { class: "small muted", text: ` · ${t("stats.insights.days", { count: g.count })}` }),
      ]),
    ]);
  return el("div", { class: "result stack-tight" }, [
    el("p", { class: "label", text: t("experiments.result.title") }),
    !r.enough_data && el("p", { class: "muted", text: t("experiments.result.notEnough", { count: r.days_needed || 3 }) }),
    el("dl", { class: "stats" }, [group(t("experiments.result.with"), r.with), group(t("experiments.result.without"), r.without)]),
    r.enough_data && r.text && el("p", { text: r.text }),
    el("p", { class: "small muted", text: t("experiments.result.note") }),
  ]);
}

function card(item) {
  const days =
    item.status === "active" && item.days && item.days.length
      ? el("fieldset", { class: "days" }, [
          el("legend", { class: "small", text: t("experiments.days") }),
          el(
            "div",
            { class: "day-checks" },
            item.days.map((day) =>
              el("label", { class: `day-check${day.future ? " is-future" : ""}` }, [
                el("input", { type: "checkbox", "data-day": day.date, checked: day.done, disabled: day.future }),
                el("span", { text: short(day.date) }),
              ]),
            ),
          ),
        ])
      : null;
  return el("li", { class: "card stack experiment", "data-id": item.id }, [
    el("div", { class: "row row-between" }, [
      el("h3", { text: item.title }),
      el("span", { class: "chip chip-tone", text: t(`experiments.status.${item.status}`) }),
    ]),
    item.description && el("p", { class: "muted", text: item.description }),
    el("p", { class: "small muted", text: `${short(item.start_date)} – ${short(item.end_date)}` }),
    days,
    item.result && resultCard(item.result),
    el("div", { class: "row" }, [
      item.status === "active" && el("button", { class: "btn btn-ghost btn-small", type: "button", "data-action": "stop", text: t("experiments.stop") }),
      el("button", { class: "btn btn-ghost btn-small", type: "button", "data-action": "delete", text: t("common.actions.delete") }),
    ]),
  ]);
}

function draw(data) {
  const list = (id, items, emptyKey) => {
    const box = clear($(id));
    if (!items.length) box.append(el("li", { class: "muted", text: t(emptyKey) }));
    else box.append(...items.map(card));
  };
  list("active", data.active || [], "experiments.noneActive");
  list("done", data.done || [], "experiments.noneDone");

  const box = clear($("suggestions"));
  const suggestions = data.suggestions || [];
  if (!suggestions.length) box.append(el("li", { class: "muted", text: t("experiments.try.none") }));
  for (const s of suggestions) {
    box.append(
      el("li", { class: "row row-between suggestion" }, [
        el("div", {}, [
          el("p", { class: "strong", text: s.title }),
          s.description && el("p", { class: "small muted", text: s.description }),
          s.why && el("p", { class: "small why", text: s.why }),
          s.days && el("p", { class: "small muted", text: t("experiments.try.length", { days: s.days, perWeek: s.days_per_week || s.days }) }),
        ]),
        el("button", { class: "btn btn-small", type: "button", "data-accept": s.key, text: t("experiments.try.accept") }),
      ]),
    );
  }
}

async function load() {
  try {
    draw(await api.get("/experiments"));
  } catch (error) {
    showError($("active"), error.message, load);
  }
}

// one listener for the whole page; the cards are redrawn after each change
document.addEventListener("click", async (event) => {
  const accept = event.target.closest("[data-accept]");
  if (accept) {
    await busy(accept, t("common.state.saving"), async () => {
      try {
        await api.post("/experiments", { suggestion: accept.dataset.accept });
        toast(t("experiments.try.started"), "success");
        await load();
      } catch (error) {
        toast(error.message, "error");
      }
    });
    return;
  }
  const action = event.target.closest("[data-action]");
  if (!action) return;
  const id = action.closest("[data-id]").dataset.id;
  const path = `/experiments/${encodeURIComponent(id)}`;
  try {
    if (action.dataset.action === "delete") {
      if (!(await confirmDialog({ message: t("experiments.confirmDelete"), confirmLabel: t("common.actions.delete"), danger: true }))) return;
      await api.delete(path);
    } else {
      await api.post(`${path}/stop`);
    }
    await load();
  } catch (error) {
    toast(error.message, "error");
  }
});

document.addEventListener("change", async (event) => {
  const box = event.target.closest("input[data-day]");
  if (!box) return;
  const id = box.closest("[data-id]").dataset.id;
  try {
    await api.put(`/experiments/${encodeURIComponent(id)}/days/${encodeURIComponent(box.dataset.day)}`, { done: box.checked });
  } catch (error) {
    box.checked = !box.checked;
    toast(error.message, "error");
  }
});

// a suggestion link from the assistant: /experiments?try=<key> highlights it
const wanted = new URLSearchParams(location.search).get("try");
if (wanted) {
  const button = document.querySelector(`[data-accept="${CSS.escape(wanted)}"]`);
  if (button) {
    button.closest("li").classList.add("is-wanted");
    button.focus();
  }
}

if (!pageData().experiments) load();
