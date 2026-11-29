// Journal list: search, filters, paging and the "new entry" form.

import { api } from "../api.js";
import { busy, clear, el, showEmpty, showError, showSkeleton, toast } from "../dom.js";
import { EMOTION_KEYS, emotionChip, emotionName, setCustomEmotions } from "../emotions.js";
import { formatDateTime, pageData, t } from "../i18n.js";
import { setupJournalForm } from "../journal-form.js";

const $ = (id) => document.getElementById(id);
let cursor = null;
let filters = {};
let aiConsent = true;
let keys = EMOTION_KEYS;

function entryCard(entry) {
  const status =
    entry.ai_status === "failed" ? t("journal.analysisFailed") : entry.ai_status === "none" ? t("journal.noAnalysis") : null;
  const emotions = entry.emotions.length ? entry.emotions : entry.emotion_tags.map((key) => ({ key }));
  return el("li", {}, [
    el("a", { class: "entry card hover-lift animate-rise", href: `/journal/${encodeURIComponent(entry.id)}` }, [
      el("span", { class: "small muted" }, [el("time", { datetime: entry.occurred_at, text: formatDateTime(entry.occurred_at) })]),
      el("span", { class: "entry-title", "data-translate": true, text: entry.title || t("journal.untitled") }),
      el("span", { class: "muted clamp", "data-translate": true, text: entry.excerpt }),
      el("span", { class: "chips" }, [
        ...emotions.slice(0, 4).map((e) => emotionChip(e.key, e.intensity)),
        ...entry.activity_tags.slice(0, 3).map((tag) => el("span", { class: "chip chip-tone", text: tag })),
        status && el("span", { class: "chip chip-muted", text: status }),
        entry.crisis && el("span", { class: "chip chip-crisis", text: t("common.crisis.title") }),
      ]),
    ]),
  ]);
}

async function load(fresh, given = null) {
  const box = $("entries");
  if (fresh && !given) {
    cursor = null;
    showSkeleton(box, 3);
  }
  let data = given;
  try {
    if (!data) data = await api.get("/journal", { ...filters, cursor, limit: 20 });
  } catch (error) {
    showError(box, error.message || t("journal.loadError"), () => load(true));
    return;
  }
  box.removeAttribute("aria-busy");
  if (fresh) clear(box);

  const filtered = Object.values(filters).some(Boolean);
  if (fresh && !data.items.length) {
    showEmpty(box, filtered ? { text: t("journal.noResults") } : { title: t("journal.emptyTitle"), text: t("journal.emptyText") });
    if (!filtered) {
      const start = el("button", { type: "button", class: "btn", text: t("journal.new") });
      start.addEventListener("click", openComposer);
      box.querySelector(".state").append(start);
    }
  } else {
    let list = box.querySelector("ul");
    if (!list) {
      list = el("ul", { class: "entrylist plain-list" });
      box.append(list);
    }
    list.append(...data.items.map(entryCard));
  }
  cursor = data.next_cursor;
  // the server-drawn "show more" is a link; with a script it loads in place
  const more = $("more");
  more.removeAttribute("href");
  more.setAttribute("role", "button");
  more.hidden = !cursor;
}

function closeComposer() {
  $("composer").hidden = true;
  $("new-entry").setAttribute("aria-expanded", "false");
  $("new-entry").focus();
}

function openComposer() {
  $("composer").hidden = false;
  $("new-entry").setAttribute("aria-expanded", "true");
  const form = setupJournalForm({
    aiConsent,
    emotionKeys: keys,
    onCancel: closeComposer,
    onSaved: (entry) => {
      toast(t("journal.form.saved"), "success");
      location.assign(`/journal/${encodeURIComponent(entry.id)}`);
    },
  });
  form.focus();
}

$("new-entry").addEventListener("click", () => ($("composer").hidden ? openComposer() : closeComposer()));
$("more").addEventListener("click", () => busy($("more"), null, () => load(false)));


// keeps the address bar in step with the filters, so a reload shows the same list.
// The search words are left out: the address ends up in the browser history.
function syncAddress(values) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value && key !== "q") params.set(key, value);
  const text = params.toString();
  history.replaceState(null, "", text ? `?${text}` : location.pathname);
}

$("filters").addEventListener("submit", (event) => {
  event.preventDefault();
  filters = {
    q: $("f-q").value.trim(),
    from: $("f-from").value,
    to: $("f-to").value,
    emotion: $("f-emotion").value,
    activity: $("f-activity").value.trim(),
  };
  syncAddress(filters);
  load(true);
});
$("filters").addEventListener("reset", () => {
  filters = {};
  syncAddress({});
  setTimeout(() => load(true));
});

async function init() {
  const initial = pageData();
  try {
    const [privacy, emotions] = await Promise.all([
      initial.privacy || api.get("/privacy"),
      initial.emotions || api.get("/emotions"),
    ]);
    aiConsent = privacy.ai_consent;
    const custom = emotions.items.filter((e) => !e.is_builtin);
    setCustomEmotions(custom);
    keys = [...EMOTION_KEYS, ...custom.map((c) => c.key)];
  } catch {
    /* defaults are fine */
  }
  $("ai-off").hidden = aiConsent;
  const params = new URLSearchParams(location.search);
  filters = Object.fromEntries(["q", "from", "to", "emotion", "activity"].map((k) => [k, params.get(k) || ""]));
  if ($("f-emotion").options.length <= 1) {
    $("f-emotion").append(...keys.map((key) => el("option", { value: key, text: emotionName(key) })));
  }
  // a writing prompt from the "For you" cards opens the form with that question
  const prompt = new URLSearchParams(location.search).get("prompt");
  if (prompt || location.hash === "#new") {
    openComposer();
    if (prompt) $("entry-title").value = prompt.slice(0, 120);
  }
  // the list is already on the page; a script only needs the paging cursor
  if (initial.journal) cursor = initial.journal.next_cursor;
  else load(true);
  if (initial.journal) {
    const more = $("more");
    more.removeAttribute("href");
    more.setAttribute("role", "button");
    more.hidden = !cursor;
  }
}

init();
