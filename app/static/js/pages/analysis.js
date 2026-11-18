// Analysis page: analyse a text without saving it, save it as an entry, and
// read the weekly or monthly summary.

import { analysisCard, consentCard } from "../analysis-view.js";
import { api } from "../api.js";
import { busy, clear, el, showError, showLoading, toast } from "../dom.js";
import { formatDate, pageData, t } from "../i18n.js";

const $ = (id) => document.getElementById(id);
let aiConsent = true;
let lastText = "";

function needConsent() {
  aiConsent = false;
  $("run").disabled = true;
  const slot = clear($("consent-slot"));
  slot.append(
    consentCard(() => {
      aiConsent = true;
      $("run").disabled = false;
      loadSummary(currentPeriod);
    }),
  );
}

$("analyze-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = $("text").value.trim();
  $("text-error").textContent = text ? "" : t("journal.form.bodyRequired");
  $("text-error").hidden = Boolean(text);
  if (!text || !aiConsent) return;

  const box = $("result");
  showLoading(box, t("analysis.running"));
  await busy($("run"), t("analysis.running"), async () => {
    try {
      const data = await api.post("/ai/analyze", { text });
      lastText = text;
      clear(box).append(analysisCard(data.analysis));
      $("save").hidden = false;
    } catch (error) {
      if (error.code === "ai_consent_required") {
        clear(box);
        needConsent();
      } else {
        showError(box, error.message || t("analysis.error"));
      }
    }
  });
});

$("save").addEventListener("click", () =>
  busy($("save"), t("common.state.saving"), async () => {
    try {
      const entry = await api.post("/journal", { body: lastText || $("text").value.trim() });
      toast(t("analysis.saved"), "success");
      location.assign(`/journal/${encodeURIComponent(entry.id)}`);
    } catch (error) {
      toast(error.message, "error");
    }
  }),
);

// ---------- summaries ----------

let currentPeriod = "week";

async function loadSummary(period) {
  currentPeriod = period;
  const box = $("summary");
  for (const button of document.querySelectorAll("[data-period]")) {
    button.setAttribute("aria-pressed", String(button.dataset.period === period));
  }
  if (!aiConsent) {
    clear(box).append(el("p", { class: "muted", text: t("analysis.consent.title") }));
    return;
  }
  const stored = pageData()[`summary_${period}`];
  if (!(stored && !stored.needs_refresh)) showLoading(box);
  try {
    // a stored summary comes with the page; ask the model only when it is missing or old
    const stored = pageData()[`summary_${period}`];
    const data = stored && !stored.needs_refresh ? stored : await api.get("/ai/summary", { period });
    const range = t("analysis.summary.range", {
      from: formatDate(data.date_from, { day: "numeric", month: "short" }),
      to: formatDate(data.date_to, { day: "numeric", month: "short" }),
    });
    clear(box).append(
      el("div", { class: "stack-tight" }, [
        el("p", { class: "small muted", text: `${range} · ${t("analysis.summary.count", { count: data.entry_count })}` }),
        el("p", { class: data.text ? "summary-text" : "muted", text: data.text || t("analysis.summary.empty") }),
        data.text && el("p", { class: "small muted", text: t("analysis.labelHint") }),
      ]),
    );
  } catch (error) {
    if (error.code === "ai_consent_required") {
      needConsent();
      clear(box).append(el("p", { class: "muted", text: t("analysis.consent.title") }));
    } else {
      showError(box, error.message, () => loadSummary(period));
    }
  }
}

for (const button of document.querySelectorAll("[data-period]")) {
  button.addEventListener("click", () => loadSummary(button.dataset.period));
}

async function init() {
  try {
    const privacy = pageData().privacy || (await api.get("/privacy"));
    if (!privacy.ai_consent) needConsent();
  } catch {
    /* the server will say if consent is missing */
  }
  loadSummary("week");
}

init();
