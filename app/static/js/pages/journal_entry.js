// One journal entry: text, edit, delete, analysis with confirm/correct, comparison.

import { analysisCard, compareCard, consentCard } from "../analysis-view.js";
import { api } from "../api.js";
import { busy, clear, confirmDialog, el, showError, showLoading, toast } from "../dom.js";
import { EMOTION_KEYS, emotionChip, setCustomEmotions } from "../emotions.js";
import { formatDate, pageData, t } from "../i18n.js";
import { setupJournalForm } from "../journal-form.js";

const $ = (id) => document.getElementById(id);
const id = $("entry").dataset.entryId;
const path = `/journal/${encodeURIComponent(id)}`;
let entry;
let aiConsent = true;
let keys = EMOTION_KEYS;

function drawEntry() {
  $("entry-heading").textContent = entry.title || t("journal.untitled");
  const edit = el("button", { type: "button", class: "btn btn-secondary btn-small", text: t("journal.entry.edit") });
  const remove = el("button", { type: "button", class: "btn btn-danger btn-small", text: t("journal.entry.delete") });

  edit.addEventListener("click", () => {
    $("entry-view").hidden = true;
    $("entry-edit").hidden = false;
    setupJournalForm({
      entry,
      aiConsent,
      emotionKeys: keys,
      onCancel: () => {
        $("entry-edit").hidden = true;
        $("entry-view").hidden = false;
      },
      onSaved: (saved) => {
        entry = saved;
        $("entry-edit").hidden = true;
        $("entry-view").hidden = false;
        toast(t("journal.form.saved"), "success");
        drawEntry();
        drawAnalysis();
        loadCompare();
      },
    }).focus();
  });

  remove.addEventListener("click", async () => {
    const ok = await confirmDialog({ message: t("journal.entry.confirmDelete"), confirmLabel: t("journal.entry.delete"), danger: true });
    if (!ok) return;
    try {
      await api.delete(path);
      toast(t("journal.entry.deleted"), "success");
      location.assign("/journal");
    } catch (error) {
      toast(error.message, "error");
    }
  });

  // the parts as children of one wrapper: el() skips the empty ones (append would print "false")
  const parts = [
    el("p", { class: "small muted" }, [el("time", { datetime: entry.occurred_at, text: t("journal.entry.written", { date: formatDate(entry.occurred_at, { day: "numeric", month: "long", year: "numeric", hour: "2-digit", minute: "2-digit" }) }) })]),
    el("div", { class: "entry-body", "data-translate": true, text: entry.body }),
    (entry.emotion_tags.length > 0 || entry.activity_tags.length > 0) &&
      el("div", { class: "chips" }, [
        ...entry.emotion_tags.map((key) => emotionChip(key)),
        ...entry.activity_tags.map((tag) => el("span", { class: "chip chip-tone", text: tag })),
      ]),
    el("div", { class: "row" }, [edit, remove]),
  ].filter(Boolean);
  clear($("entry-content")).append(...parts);
}

function drawAnalysis() {
  const box = clear($("analysis"));
  if (entry.analysis && entry.ai_status === "ok") {
    box.append(analysisCard(entry.analysis, { entryId: entry.id }));
    return;
  }
  if (!aiConsent) {
    box.append(
      consentCard(() => {
        aiConsent = true;
        drawAnalysis();
      }),
    );
    return;
  }
  const run = el("button", { type: "button", class: "btn", text: entry.ai_status === "failed" ? t("journal.entry.retry") : t("journal.entry.analyze") });
  run.addEventListener("click", analyze);
  box.append(
    el("div", { class: "stack" }, [entry.ai_status === "failed" && el("p", { class: "muted", text: t("journal.entry.failed") }), el("div", {}, [run])]),
  );
}

async function analyze() {
  const box = $("analysis");
  showLoading(box, t("journal.entry.analyzing"));
  try {
    entry = await api.post(`${path}/analyze`, {});
  } catch (error) {
    if (error.code === "ai_consent_required") aiConsent = false;
    else toast(error.message || t("analysis.error"), "error");
    entry.ai_status = entry.ai_status === "ok" ? "ok" : "failed";
  }
  drawAnalysis();
  loadCompare();
}

// the comparison asks the model, so it runs only when the reader asks for it
function loadCompare() {
  const box = clear($("compare"));
  if (!aiConsent || !entry || entry.ai_status !== "ok") return;
  const run = el("button", { type: "button", class: "btn btn-secondary btn-small", text: t("journal.entry.compare") });
  run.addEventListener("click", () =>
    busy(run, t("analysis.running"), async () => {
      try {
        const data = await api.get("/ai/compare", { entry_id: entry.id });
        clear(box).append(data.previous_count > 0 ? compareCard(data) : el("p", { class: "muted small", text: t("journal.entry.compareNone") }));
      } catch (error) {
        toast(error.message || t("analysis.error"), "error");
      }
    }),
  );
  box.append(el("div", { class: "card stack-tight" }, [el("p", { class: "small muted", text: t("journal.entry.compareHint") }), el("div", {}, [run])]));
}

async function load() {
  try {
    // the server sends the entry with the page; fetch only when it did not
    const initial = pageData();
    const [loaded, privacy, emotions] = await Promise.all([
      initial.entry || api.get(path),
      initial.privacy || api.get("/privacy").catch(() => ({ ai_consent: true })),
      initial.emotions || api.get("/emotions").catch(() => ({ items: [] })),
    ]);
    entry = loaded;
    aiConsent = privacy.ai_consent;
    const custom = emotions.items.filter((e) => !e.is_builtin);
    setCustomEmotions(custom);
    keys = [...EMOTION_KEYS, ...custom.map((c) => c.key)];
  } catch (error) {
    $("entry-heading").textContent = t("journal.title");
    $("entry-side").hidden = true;
    showError($("entry-content"), error.status === 404 ? t("journal.entry.notFound") : error.message || t("journal.entry.loadError"), error.status === 404 ? null : load);
    return;
  }
  $("entry-side").hidden = false;
  drawEntry();
  drawAnalysis();
  loadCompare();
}

load();
