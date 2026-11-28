// Activities: daily factors form, factor-mood associations, and the "For you"
// tools: breathing circle, goals, study-break timer, suggestions, writing prompts.

import { markBreathed } from "../today-steps.js";
import { api } from "../api.js";
import { busy, clear, crisisCard, el, showError, toast } from "../dom.js";
import { suggestionName } from "../emotions.js";
import { pageData, t } from "../i18n.js";

const $ = (id) => document.getElementById(id);
const SCALES = ["sleep_quality", "school_work", "social", "stress_level"];
const NUMBERS = ["sleep_hours", "physical_activity", "free_time"];
const LISTS = ["events", "achievements"];

// ---------- daily factors ----------

let examKnown = false;
const lists = Object.fromEntries(LISTS.map((key) => [key, []]));

function isoDay(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

function drawList(key) {
  const box = document.querySelector(`[data-list="${key}"] .chips`);
  clear(box).append(
    ...lists[key].map((item, index) => {
      const remove = el("button", { type: "button", class: "chip-x", "aria-label": t("activities.remove", { item }), text: "×" });
      remove.addEventListener("click", () => {
        lists[key].splice(index, 1);
        drawList(key);
      });
      return el("span", { class: "chip" }, [el("span", { text: item }), remove]);
    }),
  );
}

for (const key of LISTS) {
  const wrap = document.querySelector(`[data-list="${key}"]`);
  const input = wrap.querySelector("input");
  const add = () => {
    const value = input.value.trim().slice(0, 120);
    if (value && lists[key].length < 10) lists[key].push(value);
    input.value = "";
    drawList(key);
  };
  wrap.querySelector("button").addEventListener("click", add);
  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      add();
    }
  });
}

function fill(data) {
  const form = $("factors");
  for (const key of SCALES) {
    for (const radio of form.querySelectorAll(`input[name="${key}"]`)) radio.checked = Number(radio.value) === data[key];
  }
  for (const key of NUMBERS) form.elements[key].value = data[key] ?? "";
  // the server knows the exam period only once it sends the field
  examKnown = "exam_period" in data;
  form.querySelector("[data-exam]").hidden = !examKnown;
  form.elements.exam_period.value = data.exam_period || "none";
  for (const key of LISTS) {
    lists[key] = [...(data[key] || [])];
    drawList(key);
  }
  $("day-status").textContent = data.exists === false ? t("activities.notSaved") : "";
}

async function loadDay(given = null) {
  if (!given) $("day-status").textContent = t("common.state.loading");
  try {
    fill(given || (await api.get("/activities", { date: $("day").value })));
  } catch (error) {
    $("day-status").textContent = error.message || t("activities.loadError");
  }
}

function shiftDay(days) {
  const date = new Date(`${$("day").value}T12:00:00`);
  date.setDate(date.getDate() + days);
  if (date > new Date()) return;
  $("day").value = isoDay(date);
  loadDay();
}

$("prev-day").addEventListener("click", () => shiftDay(-1));
$("next-day").addEventListener("click", () => shiftDay(1));
$("day").addEventListener("change", loadDay);

$("factors").addEventListener("submit", async (event) => {
  event.preventDefault();
  const form = event.target;
  const body = { events: lists.events, achievements: lists.achievements };
  if (examKnown) body.exam_period = form.elements.exam_period.value;
  for (const key of SCALES) {
    const checked = form.querySelector(`input[name="${key}"]:checked`);
    body[key] = checked ? Number(checked.value) : null;
  }
  for (const key of NUMBERS) {
    const raw = form.elements[key].value;
    body[key] = raw === "" ? null : Number(raw);
  }
  await busy($("save"), t("common.state.saving"), async () => {
    try {
      const date = $("day").value;
      await api.put(`/activities?date=${encodeURIComponent(date)}`, body);
      $("factors-error").hidden = true;
      $("day-status").textContent = "";
      toast(t("activities.saved"), "success");
      loadRelation();
    } catch (error) {
      $("factors-error").textContent = error.message;
      $("factors-error").hidden = false;
    }
  });
});

// ---------- factor and mood ----------

async function loadRelation(given = null) {
  const list = $("relation");
  try {
    const data = given || (await api.get("/stats/correlations", { period: "month" }));
    const useful = data.items.filter((c) => c.r !== null && c.strength !== "none");
    clear(list).append(
      ...(useful.length
        ? useful.map((c) =>
            el("li", { class: "row" }, [
              el("span", { class: "chip chip-tone", text: t(`emotions.factor.${c.factor}`) }),
              el("span", { class: "muted", text: [t(`stats.strength.${c.strength}`), t(`stats.direction.${c.direction}`)].filter((x) => !x.startsWith("stats.")).join(", ") }),
            ]),
          )
        : [el("li", { class: "muted", text: t("stats.emptyText") })]),
    );
  } catch {
    clear(list);
  }
}

// ---------- breathing: 4 s in, 4 s hold, 6 s out, about a minute ----------

const PHASES = [
  ["inhale", 4000],
  ["hold", 4000],
  ["exhale", 6000],
];
const ROUNDS = 4;
let breathing = null;

function stopBreathing(finished) {
  if (finished) markBreathed(); // the "breathe" step on the dashboard
  clearTimeout(breathing);
  breathing = null;
  $("breath-circle").dataset.phase = "";
  $("breath-label").textContent = finished ? t("wellbeing.breathe.done") : "";
  $("breath-toggle").textContent = t("wellbeing.breathe.start");
}

function startBreathing() {
  let step = 0;
  $("breath-toggle").textContent = t("wellbeing.breathe.stop");
  const next = () => {
    if (step >= PHASES.length * ROUNDS) {
      stopBreathing(true);
      return;
    }
    const [phase, ms] = PHASES[step % PHASES.length];
    const circle = $("breath-circle");
    circle.style.setProperty("--breath-ms", `${ms}ms`);
    circle.dataset.phase = phase;
    $("breath-label").textContent = t(`wellbeing.breathe.${phase}`);
    step += 1;
    breathing = setTimeout(next, ms);
  };
  next();
}

$("breath-toggle").addEventListener("click", () => (breathing ? stopBreathing(false) : startBreathing()));

// ---------- goals ----------

function goalItem(goal) {
  const done = goal.status === "done";
  const check = el("input", { type: "checkbox", id: `goal-${goal.id}` });
  check.checked = done;
  check.addEventListener("change", async () => {
    try {
      await api.patch(`/goals/${encodeURIComponent(goal.id)}`, { status: check.checked ? "done" : "active" });
      goal.status = check.checked ? "done" : "active";
      li.classList.toggle("goal-done", check.checked);
    } catch (error) {
      check.checked = !check.checked;
      toast(error.message || t("wellbeing.goals.error"), "error");
    }
  });
  const remove = el("button", { type: "button", class: "chip-x", "aria-label": t("wellbeing.goals.remove"), text: "×" });
  remove.addEventListener("click", async () => {
    try {
      await api.patch(`/goals/${encodeURIComponent(goal.id)}`, { status: "dropped" });
      li.remove();
      if (!$("goal-list").children.length) drawGoals([]);
    } catch (error) {
      toast(error.message || t("wellbeing.goals.error"), "error");
    }
  });
  const li = el("li", { class: `goal${done ? " goal-done" : ""}` }, [check, el("label", { for: `goal-${goal.id}`, "data-translate": true, text: goal.text }), remove]);
  return li;
}

function drawGoals(goals) {
  const list = clear($("goal-list"));
  const visible = goals.filter((g) => g.status !== "dropped");
  if (!visible.length) list.append(el("li", { class: "muted", text: t("wellbeing.goals.empty") }));
  else list.append(...visible.map(goalItem));
}

async function addGoal(text, type = "goal") {
  const goal = await api.post("/goals", { text: text.slice(0, 200), type });
  const list = $("goal-list");
  if (list.querySelector(".muted")) clear(list);
  list.append(goalItem(goal));
  return goal;
}

$("goal-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const text = $("goal-text").value.trim();
  if (!text) return;
  try {
    await addGoal(text);
    $("goal-text").value = "";
  } catch (error) {
    toast(error.message || t("wellbeing.goals.error"), "error");
  }
});

async function loadGoals(given = null) {
  try {
    drawGoals((given || (await api.get("/goals"))).items);
  } catch {
    drawGoals([]);
  }
}

// ---------- study-break timer ----------

const STUDY = 25 * 60;
const BREAK = 5 * 60;
let phase = "study";
let left = STUDY;
let ticking = null;
let endsAt = 0;

function drawTimer() {
  const m = String(Math.floor(left / 60)).padStart(2, "0");
  const s = String(left % 60).padStart(2, "0");
  $("timer-time").textContent = `${m}:${s}`;
  $("timer-phase").textContent = t(`wellbeing.timer.${phase}`);
}

function tick() {
  left = Math.max(0, Math.round((endsAt - Date.now()) / 1000));
  if (left === 0) {
    phase = phase === "study" ? "break" : "study";
    left = phase === "study" ? STUDY : BREAK;
    endsAt = Date.now() + left * 1000;
    const message = t(phase === "break" ? "wellbeing.timer.breakNow" : "wellbeing.timer.studyNow");
    $("timer-announce").textContent = message;
    toast(message, "info", 8000);
    if ("Notification" in window && Notification.permission === "granted") {
      try {
        new Notification(t("common.appName"), { body: message, icon: "/static/img/icon.svg" });
      } catch {
        /* some browsers only allow this from a service worker */
      }
    }
  }
  drawTimer();
}

$("timer-toggle").addEventListener("click", () => {
  if (ticking) {
    clearInterval(ticking);
    ticking = null;
    $("timer-toggle").textContent = t("wellbeing.timer.start");
  } else {
    endsAt = Date.now() + left * 1000;
    ticking = setInterval(tick, 1000);
    $("timer-toggle").textContent = t("wellbeing.timer.pause");
  }
});

$("timer-reset").addEventListener("click", () => {
  clearInterval(ticking);
  ticking = null;
  phase = "study";
  left = STUDY;
  $("timer-toggle").textContent = t("wellbeing.timer.start");
  drawTimer();
});

// ---------- suggestions and prompts ----------

async function loadRecommendations(given = null) {
  const box = $("recommendations");
  try {
    const data = given || (await api.get("/ai/recommendations"));
    if (data.crisis) {
      clear(box).append(crisisCard());
      return;
    }
    if (!data.items.length) {
      clear(box).append(el("p", { class: "muted", text: t("wellbeing.noRecommendations") }));
      return;
    }
    clear(box).append(
      el(
        "ul",
        { class: "grid grid-3 plain-list" },
        data.items.map((item) => {
          const make = el("button", { type: "button", class: "btn btn-ghost btn-small", text: t("wellbeing.addGoal") });
          make.addEventListener("click", () =>
            busy(make, null, async () => {
              try {
                await addGoal(item.text, item.type);
                toast(t("wellbeing.goalAdded"), "success");
              } catch (error) {
                toast(error.message, "error");
              }
            }),
          );
          return el("li", { class: "card hover-lift stack-tight animate-rise" }, [
            el("span", { class: "eyebrow", text: suggestionName(item.type) }),
            el("p", { text: item.text }),
            item.type === "breathing"
              ? el("a", { class: "btn btn-mint btn-small", href: "#breathe", text: t("wellbeing.breathe.start") })
              : el("div", {}, [make]),
          ]);
        }),
      ),
    );
  } catch (error) {
    if (error.code === "ai_consent_required") clear(box);
    else showError(box, error.message || t("wellbeing.recError"));
  }
}

function drawPrompts() {
  clear($("prompts")).append(
    ...window.I18N.wellbeing.prompts.items.map((text) =>
      el("li", { class: "row row-between prompt" }, [
        el("span", { text }),
        el("a", { class: "btn btn-ghost btn-small", href: `/journal?prompt=${encodeURIComponent(text)}`, text: t("wellbeing.prompts.use") }),
      ]),
    ),
  );
}

// the server drew the day, goals, suggestions and links; the script takes the
// same data so its buttons work, and fetches only what the page lacks
const initial = pageData();
if (!$("day").value) $("day").value = isoDay(new Date());
$("day").max = isoDay(new Date());
drawTimer();
drawPrompts();
loadDay(initial.factors || null);
loadGoals(initial.goals || null);
// stored suggestions are drawn by the server; ask for fresh ones only when they are old
const recs = initial.recommendations;
if (recs && recs.needs_refresh) {
  api
    .get("/ai/recommendations", { refresh: 1 })
    .then((fresh) => loadRecommendations(fresh))
    .catch(() => loadRecommendations(recs));
} else {
  loadRecommendations(recs || null);
}
loadRelation(initial.correlations || null);
