// Mood tracker: check-in form with custom emotions and a month calendar that is also the history.
// Tapping a day shows what was saved that day (with edit and delete); tapping a second day picks a
// range. Tapping an emotion lights up the days that had it.

import { api } from "../api.js";
import { busy, clear, confirmDialog, crisisCard, el, showError, showSkeleton, toast } from "../dom.js";
import { EMOTION_KEYS, emotionChip, emotionColor, emotionFace, emotionName, setCustomEmotions } from "../emotions.js";
import { formatDate, formatDateTime, formatNumber, pageData, t } from "../i18n.js";
import { emotionPicker } from "../picker.js";
import { celebrate } from "../celebrate.js";

const $ = (id) => document.getElementById(id);
const MOOD_FACE = { 1: "sadness", 2: "disappointment", 3: "confusion", 4: "calm", 5: "joy" };

let custom = [];
let mood = null;
let editing = null;
let picker;

// ---------- form ----------

function localInputValue(date = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

const moodButtons = [1, 2, 3, 4, 5].map((value) => {
  const button = el("button", { type: "button", class: "moodbtn", "aria-pressed": "false" }, [
    emotionFace(MOOD_FACE[value], 40),
    el("span", { text: t(`dashboard.moodLabel.${value}`) }),
  ]);
  button.addEventListener("click", () => setMood(value));
  return button;
});
$("mood-buttons").replaceChildren(...moodButtons);

function setMood(value) {
  mood = value;
  moodButtons.forEach((b, i) => b.setAttribute("aria-pressed", String(i + 1 === value)));
}

function allKeys() {
  return [...EMOTION_KEYS, ...custom.map((c) => c.key)];
}

picker = emotionPicker({ keys: allKeys(), intensity: false, max: 3, label: t("mood.form.emotionsOptional") });
$("picker").replaceChildren(picker.element);

function resetForm() {
  editing = null;
  setMood(null);
  picker.set([]);
  $("note").value = "";
  $("when").value = localInputValue();
  $("form-title").textContent = t("mood.form.title");
  $("save").textContent = t("mood.form.save");
  $("cancel-edit").hidden = true;
  $("form-error").hidden = true;
  $("when-more").open = false;
}

function startEdit(item) {
  editing = item.id;
  setMood(item.mood);
  picker.set(item.emotions);
  $("note").value = item.note || "";
  $("when").value = localInputValue(new Date(item.occurred_at));
  $("form-title").textContent = t("mood.form.editTitle");
  $("save").textContent = t("mood.form.update");
  $("cancel-edit").hidden = false;
  $("when-more").open = true;
  $("form-title").scrollIntoView({ behavior: "smooth", block: "start" });
  $("mood-buttons").querySelector("button").focus({ preventScroll: true });
}

$("cancel-edit").addEventListener("click", resetForm);

$("mood-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const emotions = picker.value();
  const problem = !mood ? t("mood.form.needMood") : ""; // emotions are optional
  $("form-error").textContent = problem;
  $("form-error").hidden = !problem;
  if (problem) return;

  const body = {
    mood,
    emotions: emotions.length ? emotions : undefined,
    note: $("note").value.trim() || null,
    occurred_at: $("when").value ? new Date($("when").value).toISOString() : undefined,
  };

  await busy($("save"), t("common.state.saving"), async () => {
    try {
      // a new check-in goes through /checkin, where only the mood is required
      let saved;
      if (editing) {
        saved = await api.patch(`/moods/${encodeURIComponent(editing)}`, body);
        toast(t("mood.form.updated"), "success");
      } else {
        const result = await api.post("/checkin", body);
        saved = result.entry;
        celebrate(result.streak_days >= 2 ? `🔥 ${t("dashboard.quick.streak", { count: result.streak_days })}` : `✨ ${t("mood.form.saved")}`);
      }
      clear($("crisis-slot"));
      if (saved && saved.crisis) $("crisis-slot").append(crisisCard());
      resetForm();
      refresh();
    } catch (error) {
      $("form-error").textContent = error.message || t("common.errors.generic");
      $("form-error").hidden = false;
    }
  });
});

// ---------- custom emotions ----------

function drawCustom() {
  clear($("custom-list")).append(
    ...custom.map((item) => {
      const chip = emotionChip(item.key);
      const remove = el("button", { type: "button", class: "chip-x", "aria-label": t("mood.custom.remove", { name: item.name }), text: "×" });
      remove.addEventListener("click", async () => {
        try {
          await api.delete(`/emotions/${encodeURIComponent(item.id)}`);
          custom = custom.filter((c) => c.id !== item.id);
          setCustomEmotions(custom);
          picker.setKeys(allKeys());
          drawEmotionChips();
          drawCustom();
          toast(t("mood.custom.removed"), "success");
        } catch (error) {
          toast(error.message, "error");
        }
      });
      chip.append(remove);
      return chip;
    }),
  );
}

$("custom-create").addEventListener("click", () => {
  const name = $("custom-name").value.trim();
  if (!name) {
    $("custom-name").focus();
    return;
  }
  busy($("custom-create"), null, async () => {
    try {
      const item = await api.post("/emotions", {
        name,
        valence: Number($("custom-valence").value),
        color: $("custom-color").value,
      });
      custom.push(item);
      setCustomEmotions(custom);
      picker.setKeys(allKeys());
      drawEmotionChips();
      drawCustom();
      $("custom-name").value = "";
      toast(t("mood.custom.created"), "success");
    } catch (error) {
      toast(error.message, "error");
    }
  });
});

async function loadEmotions() {
  try {
    const data = pageData().emotions || (await api.get("/emotions"));
    custom = data.items.filter((e) => !e.is_builtin);
    setCustomEmotions(custom);
    picker.setKeys(allKeys());
    drawEmotionChips();
    drawCustom();
  } catch {
    /* built-in emotions still work */
  }
}

// ---------- calendar ----------

let month = new Date();
month.setDate(1);

function monthParam(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}

// school events (exam, test, deadline) for the shown month
let schoolEvents = (initialEvents() || {}).items || [];
function initialEvents() {
  return pageData().school_events || null;
}

function drawSchoolList() {
  const list = clear($("school-list"));
  for (const e of schoolEvents) {
    const remove = el("button", { class: "chip-x", type: "button", "aria-label": t("mood.school.remove", { title: e.title }), text: "×" });
    remove.addEventListener("click", async () => {
      try {
        await api.delete(`/school-events/${encodeURIComponent(e.id)}`);
        schoolEvents = schoolEvents.filter((x) => x.id !== e.id);
        loadCalendar(lastCalendar);
        drawSchoolList();
      } catch (error) {
        toast(error.message, "error");
      }
    });
    list.append(
      el("li", { class: "row row-between" }, [
        el("span", {}, [el("span", { class: `cal-key cal-event-${e.kind}` }), ` ${formatDate(e.date, { day: "numeric", month: "short" })} · ${e.title}`]),
        remove,
      ]),
    );
  }
}

async function loadSchoolEvents() {
  try {
    schoolEvents = (await api.get("/school-events", { month: monthParam(month) })).items || [];
  } catch {
    schoolEvents = [];
  }
  drawSchoolList();
}

$("school-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const body = { date: $("school-date").value, kind: $("school-kind").value, title: $("school-title").value.trim() };
  if (!body.date || !body.title) {
    toast(t("mood.school.missing"), "error");
    return;
  }
  try {
    const saved = await api.post("/school-events", body);
    if (body.date.slice(0, 7) === monthParam(month)) schoolEvents.push(saved);
    $("school-title").value = "";
    drawSchoolList();
    loadCalendar(lastCalendar);
    toast(t("mood.school.added"), "success");
  } catch (error) {
    toast(error.message, "error");
  }
});

let lastCalendar = null;

async function loadCalendar(given) {
  const box = $("calendar");
  $("cal-month").textContent = formatDate(month, { month: "long", year: "numeric" });
  let data = given;
  if (!data) {
    showSkeleton(box, 1);
    try {
      data = await api.get("/moods/calendar", { month: monthParam(month) });
    } catch (error) {
      showError(box, error.message, () => loadCalendar());
      return;
    }
  }
  box.removeAttribute("aria-busy");
  lastCalendar = data;
  const byDay = new Map(data.days.map((d) => [String(d.date).slice(0, 10), d]));
  const first = new Date(month);
  const offset = (first.getDay() + 6) % 7; // Monday first
  const daysInMonth = new Date(month.getFullYear(), month.getMonth() + 1, 0).getDate();
  const todayKey = new Date().toDateString();

  const cells = [];
  for (let i = 0; i < offset; i += 1) cells.push(el("span", { class: "cal-cell cal-blank", "aria-hidden": "true" }));
  const todayStart = new Date();
  todayStart.setHours(0, 0, 0, 0);
  const levels = [0, 0, 0, 0, 0, 0]; // days per mood level 1..5, for the month strip

  for (let day = 1; day <= daysInMonth; day += 1) {
    const date = new Date(month.getFullYear(), month.getMonth(), day);
    const key = `${monthParam(month)}-${String(day).padStart(2, "0")}`;
    const info = byDay.get(key);
    let label = info
      ? t("mood.calendar.day", { date: formatDate(date), count: info.count, mood: formatNumber(info.avg_mood) })
      : t("mood.calendar.empty", { date: formatDate(date) });
    if (info && info.top_emotion) label += ` · ${emotionName(info.top_emotion)}`;
    const classes = ["cal-cell", "cal-day"];
    if (date.toDateString() === todayKey) classes.push("cal-today");
    if (date > todayStart) classes.push("cal-future");
    const cell = el("button", { type: "button", class: classes.join(" "), "data-key": key }, [el("span", { class: "cal-num", text: String(day) })]);
    cell.addEventListener("click", () => pickDay(key));

    // a day with check-ins: the face of its average mood, on that mood's colour
    if (info) {
      const level = Math.max(1, Math.min(5, Math.round(info.avg_mood)));
      levels[level] += 1;
      const face = emotionFace(MOOD_FACE[level], 28);
      face.classList.add("cal-face");
      cell.classList.add("cal-has");
      cell.style.setProperty("--mood", emotionColor(MOOD_FACE[level]));
      cell.style.setProperty("--i", String(day));
      cell.append(face);
      if (info.count > 1) cell.append(el("span", { class: "cal-count", "aria-hidden": "true", text: String(info.count) }));
    }

    const evs = schoolEvents.filter((e) => String(e.date).slice(0, 10) === key);
    if (evs.length) {
      cell.classList.add("cal-event", `cal-event-${evs[0].kind}`);
      label += `. ${evs.map((e) => e.title).join(", ")}`;
    }
    cell.setAttribute("aria-label", label);
    cell.title = label;
    markSelection(cell, key);
    cells.push(cell);
  }

  drawMonthStrip(levels);
  drawEmotionChips();
  applyEmotionMarks();

  clear(box).append(
    el("div", { class: "cal-grid cal-head", "aria-hidden": "true" }, window.I18N.mood.calendar.weekdays.map((d) => el("span", { text: d }))),
    el("div", { class: "cal-grid" }, cells),
  );
}

// the month at a glance: one coloured part per mood, as wide as its number of days
function drawMonthStrip(levels) {
  const strip = $("cal-mix");
  const total = levels.reduce((sum, n) => sum + n, 0);
  strip.hidden = !total;
  if (!total) return;
  const parts = [];
  for (let level = 1; level <= 5; level += 1) {
    if (!levels[level]) continue;
    const text = t("mood.calendar.mixDay", { label: t(`dashboard.moodLabel.${level}`), count: levels[level] });
    parts.push(el("span", { class: "cal-mix-part", title: text, style: { flexGrow: String(levels[level]), background: emotionColor(MOOD_FACE[level]) } }, [el("span", { class: "sr-only", text })]));
  }
  strip.replaceChildren(...parts);
}

$("cal-prev").addEventListener("click", async () => {
  month.setMonth(month.getMonth() - 1);
  await loadSchoolEvents();
  loadCalendar();
});
$("cal-next").addEventListener("click", async () => {
  month.setMonth(month.getMonth() + 1);
  await loadSchoolEvents();
  loadCalendar();
});
// links in the server-drawn page still work without a script; with one, stay on the page
for (const link of document.querySelectorAll("#cal-prev, #cal-next")) link.removeAttribute("href");

// ---------- picking days: the calendar is the history ----------

let range = { from: "", to: "" };
let filters = { emotion: "" };
let cursor = null;

// "2026-11-27" as a local date, so the day never shifts with the time zone
function keyDate(key) {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(y, m - 1, d);
}

const shortDate = (key) => formatDate(keyDate(key), { day: "numeric", month: "short" });

function markSelection(cell, key) {
  const on = Boolean(range.from) && key >= range.from && key <= range.to;
  cell.classList.toggle("cal-picked", on && (key === range.from || key === range.to));
  cell.classList.toggle("cal-in-range", on && key !== range.from && key !== range.to);
  cell.setAttribute("aria-pressed", String(on));
}

// first tap: that day; second tap on another day: the range between them; then start over
function pickDay(key) {
  if (!range.from || range.from !== range.to) range = { from: key, to: key };
  else if (key === range.from) range = { from: "", to: "" };
  else range = key < range.from ? { from: key, to: range.from } : { from: range.from, to: key };
  applyRange();
}

function clearRange() {
  range = { from: "", to: "" };
  applyRange();
}

function applyRange() {
  syncAddress();
  for (const cell of document.querySelectorAll("#calendar .cal-day")) markSelection(cell, cell.dataset.key);
  drawDayPanel();
}

// the address bar follows the picked days and emotion, so a reload shows the same thing
function syncAddress() {
  const params = new URLSearchParams();
  if (range.from) params.set("from", range.from);
  if (range.to) params.set("to", range.to);
  if (filters.emotion) params.set("emotion", filters.emotion);
  const text = params.toString();
  history.replaceState(null, "", text ? `?${text}` : location.pathname);
}

function rangeLabel() {
  return range.from === range.to ? formatDate(keyDate(range.from)) : t("mood.calendar.range", { from: shortDate(range.from), to: shortDate(range.to) });
}

// after saving, editing or deleting: fresh colours on the calendar and a fresh panel
function refresh() {
  loadCalendar();
  drawDayPanel();
}

// ---------- emotions: tap one to light up the days that had it ----------

function monthEmotions() {
  const counts = new Map();
  for (const day of (lastCalendar && lastCalendar.days) || []) {
    for (const key of day.emotions || []) counts.set(key, (counts.get(key) || 0) + 1);
  }
  const keys = [...counts.keys()].sort((a, b) => counts.get(b) - counts.get(a));
  if (filters.emotion && !keys.includes(filters.emotion)) keys.unshift(filters.emotion);
  return keys;
}

function drawEmotionChips() {
  const box = $("cal-emotions");
  const keys = monthEmotions();
  box.hidden = !keys.length;
  box.replaceChildren(
    ...keys.map((key) => {
      const chip = el("button", { type: "button", class: "chip chip-emotion", "aria-pressed": String(key === filters.emotion), text: emotionName(key) });
      chip.style.setProperty("--emo", emotionColor(key));
      chip.addEventListener("click", () => {
        filters.emotion = filters.emotion === key ? "" : key;
        syncAddress();
        drawEmotionChips();
        applyEmotionMarks();
        drawDayPanel();
      });
      return chip;
    }),
  );
}

function applyEmotionMarks() {
  const byDay = new Map(((lastCalendar && lastCalendar.days) || []).map((d) => [String(d.date).slice(0, 10), d]));
  for (const cell of document.querySelectorAll("#calendar .cal-day")) {
    const day = byDay.get(cell.dataset.key);
    const match = Boolean(filters.emotion && day && (day.emotions || []).includes(filters.emotion));
    cell.classList.toggle("cal-match", match);
    cell.classList.toggle("cal-dim", Boolean(filters.emotion) && !match);
  }
}

// ---------- the panel under the calendar ----------

function moodRow(item, withDate) {
  const when = withDate ? formatDateTime(item.occurred_at) : formatDate(item.occurred_at, { hour: "2-digit", minute: "2-digit" });
  const edit = el("button", { type: "button", class: "iconbtn day-action", "aria-label": t("common.actions.edit"), title: t("common.actions.edit"), text: "✎" });
  const remove = el("button", { type: "button", class: "iconbtn day-action", "aria-label": t("common.actions.delete"), title: t("common.actions.delete"), text: "✕" });
  edit.addEventListener("click", () => startEdit(item));
  remove.addEventListener("click", async () => {
    if (!(await confirmDialog({ message: t("mood.history.confirmDelete"), confirmLabel: t("common.actions.delete"), danger: true }))) return;
    try {
      await api.delete(`/moods/${encodeURIComponent(item.id)}`);
      toast(t("mood.history.deleted"), "success");
      refresh();
    } catch (error) {
      toast(error.message, "error");
    }
  });
  return el("li", { class: "day-item animate-rise" }, [
    emotionFace(MOOD_FACE[item.mood], 32),
    el("div", { class: "grow stack-tight" }, [
      el("p", { class: "small muted" }, [el("time", { datetime: item.occurred_at, text: when })]),
      el("div", { class: "chips" }, item.emotions.map((e) => emotionChip(e.key, e.intensity))),
      item.note && el("p", { class: "small", "data-translate": true, text: item.note }),
    ]),
    el("div", { class: "day-actions" }, [edit, remove]),
  ]);
}

function entryRow(entry) {
  return el("li", {}, [
    el("a", { class: "day-item day-link", href: `/journal/${encodeURIComponent(entry.id)}` }, [
      el("span", { class: "day-icon", "aria-hidden": "true", text: "✎" }),
      el("div", { class: "grow" }, [
        el("p", { class: "strong", "data-translate": true, text: entry.title || t("dashboard.recent.untitled") }),
        el("p", { class: "small muted day-excerpt", "data-translate": true, text: entry.excerpt }),
      ]),
    ]),
  ]);
}

function addForDay(key) {
  const button = el("button", { type: "button", class: "btn btn-small", text: t("mood.calendar.addHere") });
  button.addEventListener("click", () => {
    resetForm();
    const day = keyDate(key);
    const now = new Date();
    day.setHours(now.getHours(), now.getMinutes());
    $("when").value = localInputValue(day);
    $("when-more").open = true;
    $("form-title").scrollIntoView({ behavior: "smooth", block: "start" });
  });
  return button;
}

let panelRequest = 0;

async function drawDayPanel() {
  const box = $("day-panel");
  const ask = ++panelRequest;
  const single = range.from && range.from === range.to;
  const head = el("div", { class: "row row-between" }, [el("p", { class: "strong", text: range.from ? rangeLabel() : t("mood.calendar.latest") })]);
  if (range.from) {
    const close = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("mood.calendar.clear") });
    close.addEventListener("click", clearRange);
    head.append(close);
  }
  clear(box).append(head, el("div", { class: "skeleton day-skeleton", "aria-hidden": "true" }));

  const query = { from: range.from || undefined, to: range.to || undefined, emotion: filters.emotion || undefined };
  let moods;
  let entries = { items: [] };
  try {
    [moods, entries] = await Promise.all([
      api.get("/moods", { ...query, limit: range.from ? 20 : 3 }),
      range.from ? api.get("/journal", { ...query, limit: single ? 10 : 50 }).catch(() => ({ items: [] })) : entries,
    ]);
  } catch (error) {
    if (ask === panelRequest) showError(box, error.message, drawDayPanel);
    return;
  }
  if (ask !== panelRequest) return; // a newer tap won
  box.lastElementChild.remove();
  cursor = range.from ? moods.next_cursor : null;

  if (!range.from) box.append(el("p", { class: "hint", text: t("mood.calendar.pick") }));
  if (!moods.items.length && !entries.items.length) {
    box.append(el("p", { class: "muted", text: range.from ? t("mood.calendar.nothing") : t("mood.history.emptyText") }));
    if (single) box.append(el("div", {}, [addForDay(range.from)]));
    return;
  }

  if (range.from && !single) {
    const count = (list) => `${list.items.length}${list.next_cursor ? "+" : ""}`;
    box.append(el("p", { class: "day-summary", text: t("mood.calendar.rangeSummary", { moods: count(moods), entries: count(entries) }) }));
  }
  const list = el("ul", { class: "plain-list day-list" }, moods.items.map((item) => moodRow(item, !single)));
  box.append(list);

  if (cursor) {
    const more = el("button", { type: "button", class: "btn btn-secondary btn-small", text: t("common.actions.loadMore") });
    more.addEventListener("click", () =>
      busy(more, null, async () => {
        try {
          const next = await api.get("/moods", { ...query, cursor, limit: 20 });
          list.append(...next.items.map((item) => moodRow(item, true)));
          cursor = next.next_cursor;
          more.hidden = !cursor;
        } catch (error) {
          toast(error.message, "error");
        }
      }),
    );
    box.append(el("div", {}, [more]));
  }

  if (single && entries.items.length) box.append(el("ul", { class: "plain-list day-list" }, entries.items.map(entryRow)));
  if (range.from && !single && entries.items.length) {
    const params = new URLSearchParams({ from: range.from, to: range.to });
    if (filters.emotion) params.set("emotion", filters.emotion);
    box.append(el("a", { class: "btn btn-secondary btn-small", href: `/journal?${params}`, text: t("mood.calendar.journalLink", { count: `${entries.items.length}${entries.next_cursor ? "+" : ""}` }) }));
  }
}

// ---------- start ----------

resetForm();
const initial = pageData();
const params = new URLSearchParams(location.search);
const isDay = (value) => /^\d{4}-\d{2}-\d{2}$/.test(value || "");
filters.emotion = params.get("emotion") || "";
if (isDay(params.get("from"))) {
  const from = params.get("from");
  const to = isDay(params.get("to")) && params.get("to") >= from ? params.get("to") : from;
  range = { from, to };
}
if (initial.calendar && initial.calendar.month) {
  const [y, m] = initial.calendar.month.split("-").map(Number);
  month = new Date(y, m - 1, 1);
}
loadEmotions();
loadCalendar(initial.calendar);
if (initial.school_events) drawSchoolList(); // the remove buttons need the script
else loadSchoolEvents().then(() => schoolEvents.length && loadCalendar(lastCalendar));
drawDayPanel();
