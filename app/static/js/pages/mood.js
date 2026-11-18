// Mood tracker: check-in form with custom emotions, month calendar, history with filters.

import { api } from "../api.js";
import { busy, clear, confirmDialog, crisisCard, el, showEmpty, showError, showSkeleton, toast } from "../dom.js";
import { EMOTION_KEYS, emotionChip, emotionFace, emotionName, setCustomEmotions } from "../emotions.js";
import { formatDate, formatDateTime, formatNumber, pageData, t } from "../i18n.js";
import { emotionPicker } from "../picker.js";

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

picker = emotionPicker({ keys: allKeys() });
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
  $("form-title").scrollIntoView({ behavior: "smooth", block: "start" });
  $("mood-buttons").querySelector("button").focus({ preventScroll: true });
}

$("cancel-edit").addEventListener("click", resetForm);

$("mood-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const emotions = picker.value();
  const problem = !mood ? t("mood.form.needMood") : !emotions.length ? t("mood.form.needEmotion") : "";
  $("form-error").textContent = problem;
  $("form-error").hidden = !problem;
  if (problem) return;

  const body = {
    mood,
    emotions,
    note: $("note").value.trim() || null,
    occurred_at: $("when").value ? new Date($("when").value).toISOString() : undefined,
  };

  await busy($("save"), t("common.state.saving"), async () => {
    try {
      const saved = editing ? await api.patch(`/moods/${encodeURIComponent(editing)}`, body) : await api.post("/moods", body);
      toast(t(editing ? "mood.form.updated" : "mood.form.saved"), "success");
      clear($("crisis-slot"));
      if (saved && saved.crisis) $("crisis-slot").append(crisisCard());
      resetForm();
      loadHistory(true);
      loadCalendar();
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
          fillEmotionFilter();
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
      fillEmotionFilter();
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
    fillEmotionFilter();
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
  for (let day = 1; day <= daysInMonth; day += 1) {
    const date = new Date(month.getFullYear(), month.getMonth(), day);
    const key = `${monthParam(month)}-${String(day).padStart(2, "0")}`;
    const info = byDay.get(key);
    const label = info
      ? t("mood.calendar.day", { date: formatDate(date), count: info.count, mood: formatNumber(info.avg_mood) })
      : t("mood.calendar.empty", { date: formatDate(date) });
    const cell = el("span", { class: `cal-cell${info ? " cal-has" : ""}${date.toDateString() === todayKey ? " cal-today" : ""}`, role: "img", "aria-label": label, title: label }, [
      el("span", { text: String(day) }),
    ]);
    const evs = schoolEvents.filter((e) => String(e.date).slice(0, 10) === key);
    if (evs.length) {
      cell.classList.add("cal-event", `cal-event-${evs[0].kind}`);
      const full = `${label}. ${evs.map((e) => e.title).join(", ")}`;
      cell.setAttribute("aria-label", full);
      cell.title = full;
    }
    if (info) {
      const level = Math.max(1, Math.min(5, Math.round(info.avg_mood)));
      cell.style.setProperty("--level", String(level));
      if (level >= 4) cell.classList.add("cal-strong");
    }
    cells.push(cell);
  }

  clear(box).append(
    el("div", { class: "cal-grid cal-head", "aria-hidden": "true" }, window.I18N.mood.calendar.weekdays.map((d) => el("span", { text: d }))),
    el("div", { class: "cal-grid" }, cells),
  );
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

// ---------- history ----------

let cursor = null;
let filters = {};

function fillEmotionFilter() {
  const select = $("f-emotion");
  const current = select.value;
  select.replaceChildren(
    el("option", { value: "", text: t("mood.history.anyEmotion") }),
    ...allKeys().map((key) => el("option", { value: key, text: emotionName(key) })),
  );
  select.value = allKeys().includes(current) ? current : "";
}

function historyItem(item) {
  const edit = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("common.actions.edit") });
  const remove = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("common.actions.delete") });
  const li = el("li", { class: "card hover-lift history-item animate-rise" }, [
    el("div", { class: "row" }, [
      emotionFace(MOOD_FACE[item.mood], 40),
      el("div", { class: "grow" }, [
        el("p", { class: "strong", text: t(`dashboard.moodLabel.${item.mood}`) }),
        el("p", { class: "small muted" }, [el("time", { datetime: item.occurred_at, text: formatDateTime(item.occurred_at) })]),
      ]),
      el("div", { class: "row" }, [edit, remove]),
    ]),
    el("div", { class: "chips" }, item.emotions.map((e) => emotionChip(e.key, e.intensity))),
    item.note && el("p", { text: item.note }),
  ]);
  edit.addEventListener("click", () => startEdit(item));
  remove.addEventListener("click", async () => {
    if (!(await confirmDialog({ message: t("mood.history.confirmDelete"), confirmLabel: t("common.actions.delete"), danger: true }))) return;
    try {
      await api.delete(`/moods/${encodeURIComponent(item.id)}`);
      li.remove();
      toast(t("mood.history.deleted"), "success");
      loadCalendar();
      if (!$("history").querySelector("li")) loadHistory(true);
    } catch (error) {
      toast(error.message, "error");
    }
  });
  return li;
}

async function loadHistory(fresh = false, given = null) {
  const box = $("history");
  if (fresh && !given) {
    cursor = null;
    showSkeleton(box, 3);
  }
  let data = given;
  try {
    if (!data) data = await api.get("/moods", { ...filters, cursor, limit: 20 });
  } catch (error) {
    showError(box, error.message || t("mood.history.loadError"), () => loadHistory(true));
    return;
  }
  box.removeAttribute("aria-busy");
  if (fresh) clear(box);
  if (fresh && !data.items.length) {
    showEmpty(box, { title: t("mood.history.emptyTitle"), text: t("mood.history.emptyText") });
  } else {
    let list = box.querySelector("ul");
    if (!list) {
      list = el("ul", { class: "plain-list stack" });
      box.append(list);
    }
    list.append(...data.items.map(historyItem));
  }
  cursor = data.next_cursor;
  $("more").hidden = !cursor;
}

$("more").addEventListener("click", () => busy($("more"), null, () => loadHistory(false)));


// keeps the address bar in step with the filters, so a reload shows the same list
function syncAddress(values) {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(values)) if (value) params.set(key, value);
  const text = params.toString();
  history.replaceState(null, "", text ? `?${text}` : location.pathname);
}

$("filters").addEventListener("submit", (event) => {
  event.preventDefault();
  filters = { from: $("f-from").value, to: $("f-to").value, emotion: $("f-emotion").value };
  syncAddress(filters);
  loadHistory(true);
});
$("filters").addEventListener("reset", () => {
  filters = {};
  syncAddress({});
  setTimeout(() => loadHistory(true));
});

resetForm();
const initial = pageData();
const params = new URLSearchParams(location.search);
filters = { from: params.get("from") || "", to: params.get("to") || "", emotion: params.get("emotion") || "" };
if (initial.calendar && initial.calendar.month) {
  const [y, m] = initial.calendar.month.split("-").map(Number);
  month = new Date(y, m - 1, 1);
}
loadEmotions().then(() => {
  $("f-emotion").value = filters.emotion;
});
loadCalendar(initial.calendar);
if (initial.school_events) drawSchoolList(); // the remove buttons need the script
else loadSchoolEvents().then(() => schoolEvents.length && loadCalendar(lastCalendar));
loadHistory(true, initial.moods);
