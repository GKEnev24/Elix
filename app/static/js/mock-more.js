// More mock routes: analysis, assistant, goals, activities, statistics, Mood Map,
// account and notifications. Same shapes as app/schemas. Used only by mock.js.

import { ApiError } from "./errors.js";
import { EMOTIONS, EMOTION_COLORS, moodScore } from "./emotions.js";

const FACTORS = ["sleep_quality", "sleep_hours", "school_work", "physical_activity", "social", "free_time", "stress_level"];
const CRISIS_WORDS = ["не искам да живея", "да се самоубия", "искам да умра", "kill myself", "want to die", "end my life"];

const dayKey = (value) => {
  const d = new Date(value);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};
const now = () => new Date().toISOString();
const round = (n, d = 2) => Math.round(n * 10 ** d) / 10 ** d;
const avg = (list) => (list.length ? list.reduce((a, b) => a + b, 0) / list.length : null);
const notFound = () => new ApiError(404, "not_found", "");
const isCrisis = (text) => CRISIS_WORDS.some((w) => (text || "").toLowerCase().includes(w));

function since(days) {
  return Date.now() - days * 86400000;
}

function colorOf(s, key) {
  if (key in EMOTION_COLORS) return EMOTION_COLORS[key];
  const custom = s.custom_emotions.find((e) => e.key === key);
  return custom ? custom.color : "#8a94a6";
}

function valenceOf(s, key) {
  if (key in EMOTIONS) return EMOTIONS[key];
  const custom = s.custom_emotions.find((e) => e.key === key);
  return custom ? custom.valence : 0;
}

// a keyword guess, good enough to show the cards while the model is not wired up
export function fakeAnalysis(text) {
  const lower = (text || "").toLowerCase();
  const rules = [
    [["контролно", "изпит", "оценк", "test", "exam", "grade", "училищ", "school"], "stress", "school"],
    [["тъжн", "плака", "sad", "cry"], "sadness", "self"],
    [["приятел", "friend"], "joy", "friends"],
    [["сам ", "самот", "alone", "lonely"], "loneliness", "friends"],
    [["спах", "сън", "sleep", "tired", "уморен"], "tiredness", "sleep"],
    [["мама", "татко", "семейств", "family", "mum", "dad"], "anger", "family"],
    [["притесн", "тревож", "worr", "anxious"], "anxiety", "future"],
    [["благодар", "thank", "grateful"], "gratitude", "friends"],
  ];
  const emotions = [];
  const triggers = new Set();
  for (const [words, emotion, trigger] of rules) {
    if (words.some((w) => lower.includes(w))) {
      emotions.push({ key: emotion, intensity: 3 + (emotions.length % 2) });
      triggers.add(trigger);
    }
  }
  if (!emotions.length) emotions.push({ key: "calm", intensity: 3 });
  if (!triggers.size) triggers.add("other");
  const crisis = isCrisis(text);
  const bg = /[а-я]/i.test(text);
  return {
    emotions: emotions.slice(0, 4),
    ai_emotions: emotions.slice(0, 4),
    user_emotions: null,
    confirmed: false,
    triggers: [...triggers].slice(0, 3),
    stress_factors: lower.includes("контролно") || lower.includes("exam") ? [bg ? "напрежение от изпит" : "exam pressure"] : [],
    topics: [],
    mood_score: moodScore(emotions),
    reflection: crisis ? "" : bg ? "Звучи като ден, в който много неща се събраха наведнъж. Нормално е да се чувстваш така." : "It sounds like a lot came together at once today. It is normal to feel this way.",
    suggestions: crisis
      ? []
      : [
          { type: "breathing", text: bg ? "Направи едноминутно упражнение за дишане." : "Try a one-minute breathing exercise." },
          { type: "journaling_prompt", text: bg ? "Напиши кое беше най-трудното и защо." : "Write down what was hardest and why." },
        ],
    crisis,
    disclaimer_shown: true,
    analyzed_at: now(),
  };
}

function moodsSince(s, days) {
  return s.moods.filter((m) => new Date(m.occurred_at).getTime() >= since(days));
}

function emotionCounts(s, items) {
  const map = new Map();
  for (const item of items) {
    for (const e of item.emotions) {
      const row = map.get(e.key) || { key: e.key, count: 0, sum: 0 };
      row.count += 1;
      row.sum += e.intensity;
      map.set(e.key, row);
    }
  }
  return [...map.values()].sort((a, b) => b.count - a.count).map((r) => ({ key: r.key, count: r.count, avg_intensity: round(r.sum / r.count, 1) }));
}

function allItems(s, days) {
  const journal = s.journal
    .filter((j) => j.analysis && new Date(j.occurred_at).getTime() >= since(days))
    .map((j) => ({ emotions: j.analysis.emotions, occurred_at: j.occurred_at, score: j.analysis.mood_score, triggers: j.analysis.triggers }));
  const moods = moodsSince(s, days).map((m) => ({ emotions: m.emotions, occurred_at: m.occurred_at, score: m.mood_score, triggers: [] }));
  return [...journal, ...moods];
}

function trendPoints(items, days, bucket = "day") {
  const points = [];
  const step = bucket === "week" ? 7 : 1;
  for (let back = days - step; back >= 0; back -= step) {
    const start = new Date(since(back + step - 1));
    const end = new Date(since(back - 1));
    const inside = items.filter((i) => {
      const t = new Date(i.occurred_at);
      return t >= new Date(dayKey(start)) && t < new Date(dayKey(end));
    });
    points.push({ start: dayKey(start), avg_mood: inside.length ? round(avg(inside.map((i) => i.score))) : null, count: inside.length });
  }
  return points;
}

function byWeekday(items) {
  const rows = [];
  for (let d = 0; d < 7; d += 1) {
    const inside = items.filter((i) => (new Date(i.occurred_at).getDay() + 6) % 7 === d);
    if (inside.length) rows.push({ weekday: d, avg_mood: round(avg(inside.map((i) => i.score))), count: inside.length });
  }
  return rows;
}

function triggerMoods(items) {
  const map = new Map();
  for (const item of items) {
    for (const key of item.triggers) {
      const row = map.get(key) || { key, count: 0, scores: [] };
      row.count += 1;
      row.scores.push(item.score);
      map.set(key, row);
    }
  }
  return [...map.values()].sort((a, b) => b.count - a.count).map((r) => ({ key: r.key, count: r.count, avg_mood: round(avg(r.scores)) }));
}

function correlations(s) {
  const days = Object.values(s.factors);
  return ["sleep_quality", "sleep_hours", "school_work", "physical_activity", "social", "free_time", "stress_level"].map((factor, i) => {
    const count = days.filter((d) => d[factor] !== null && d[factor] !== undefined).length;
    if (count < 7) return { factor, r: null, days: count, strength: "none", direction: "none" };
    const r = [0.52, 0.38, -0.47, 0.21, 0.33, 0.12, -0.61][i];
    const a = Math.abs(r);
    return { factor, r, days: count, strength: a > 0.5 ? "strong" : a > 0.3 ? "moderate" : a > 0.1 ? "weak" : "none", direction: r > 0 ? "positive" : "negative" };
  });
}

function seedFactors() {
  const factors = {};
  for (let back = 1; back <= 14; back += 1) {
    const date = dayKey(since(back));
    const weekday = (new Date(since(back)).getDay() + 6) % 7;
    factors[date] = {
      date,
      exists: true,
      sleep_quality: weekday >= 5 ? 4 : 2 + (back % 3),
      sleep_hours: weekday >= 5 ? 9 : 6.5,
      school_work: weekday >= 5 ? 1 : 4,
      physical_activity: 20 + (back % 4) * 10,
      social: 2 + (back % 4),
      free_time: weekday >= 5 ? 240 : 90,
      stress_level: weekday >= 5 ? 2 : 4,
      events: [],
      achievements: [],
    };
  }
  return factors;
}

// adds what is missing to an old saved mock state
export function upgrade(s) {
  s.factors = s.factors || seedFactors();
  s.goals = s.goals || [];
  s.conversations = s.conversations || [];
  s.notification_settings = s.notification_settings || {
    enabled: true,
    checkin_enabled: true,
    checkin_time: "20:00",
    journal_enabled: false,
    journal_time: "21:00",
    weekly_summary_enabled: true,
    goal_reminders_enabled: true,
  };
  if (!s.notifications.length && !s.notifications_seeded) {
    s.notifications_seeded = true;
    s.notifications.push({ id: "n1", type: "weekly_summary", text: "Обобщението ти за седмицата е готово.", created_at: now(), read_at: null });
  }
  for (const j of s.journal) {
    if (j.analysis && !j.analysis.ai_emotions) {
      Object.assign(j.analysis, { ai_emotions: j.analysis.emotions, user_emotions: null, confirmed: false, analyzed_at: j.occurred_at });
    }
  }
  if (!("consent_at" in s.privacy)) s.privacy.consent_at = s.privacy.ai_consent ? now() : null;
  return s;
}

const consent = (s) => {
  if (!s.privacy.ai_consent) throw new ApiError(403, "ai_consent_required", "");
};

const journalById = (s, id) => {
  const entry = s.journal.find((j) => j.id === id);
  if (!entry) throw notFound();
  return entry;
};

export const MORE_ROUTES = [
  [
    "GET",
    /^\/moods\/calendar$/,
    (s, { query }) => {
      const month = (query && query.month) || dayKey(new Date()).slice(0, 7);
      const days = new Map();
      for (const m of s.moods) {
        const key = dayKey(m.occurred_at);
        if (!key.startsWith(month)) continue;
        const row = days.get(key) || { date: key, moods: [], emotions: [] };
        row.moods.push(m.mood);
        row.emotions.push(...m.emotions.map((e) => e.key));
        days.set(key, row);
      }
      return {
        month,
        days: [...days.values()].map((d) => ({ date: d.date, count: d.moods.length, avg_mood: round(avg(d.moods)), top_emotion: d.emotions[0] || null })),
      };
    },
  ],

  ["GET", /^\/account\/profile$/, (s) => s.profile],
  [
    "PATCH",
    /^\/account\/profile$/,
    (s, { body }) => {
      Object.assign(s.profile, body);
      if (s.user) Object.assign(s.user, body);
      return s.profile;
    },
  ],
  [
    "POST",
    /^\/account\/change-password$/,
    (s, { body }) => {
      if (String(body.current_password).startsWith("wrong")) throw new ApiError(400, "invalid_credentials", "");
      return { ok: true };
    },
  ],
  [
    "DELETE",
    /^\/account$/,
    (s, { body }) => {
      if (String(body.password).startsWith("wrong")) throw new ApiError(400, "invalid_credentials", "");
      s.reset = true;
      return { ok: true };
    },
  ],
  [
    "DELETE",
    /^\/privacy\/data$/,
    (s, { body }) => {
      if (String(body.password).startsWith("wrong")) throw new ApiError(400, "invalid_credentials", "");
      s.journal = [];
      s.moods = [];
      s.conversations = [];
      return { ok: true };
    },
  ],

  [
    "POST",
    /^\/ai\/analyze$/,
    (s, { body }) => {
      consent(s);
      return { analysis: fakeAnalysis(body.text) };
    },
  ],
  [
    "POST",
    /^\/journal\/([\w-]+)\/analyze$/,
    (s, { params }) => {
      consent(s);
      const entry = journalById(s, params[0]);
      entry.analysis = fakeAnalysis(entry.body);
      entry.ai_status = "ok";
      return entry;
    },
  ],
  [
    "POST",
    /^\/journal\/([\w-]+)\/analysis\/confirm$/,
    (s, { params, body }) => {
      const entry = journalById(s, params[0]);
      if (!entry.analysis) throw new ApiError(409, "no_analysis", "");
      entry.analysis.confirmed = true;
      if (body.emotions) {
        entry.analysis.user_emotions = body.emotions;
        entry.analysis.emotions = body.emotions;
        entry.analysis.mood_score = moodScore(body.emotions);
      }
      return entry;
    },
  ],
  [
    "GET",
    /^\/ai\/compare$/,
    (s, { query }) => {
      consent(s);
      const entry = journalById(s, query.entry_id);
      const earlier = s.journal.filter((j) => j.analysis && new Date(j.occurred_at) < new Date(entry.occurred_at));
      const before = avg(earlier.map((j) => j.analysis.mood_score));
      const delta = before === null || !entry.analysis ? null : round(entry.analysis.mood_score - before);
      return {
        entry_id: entry.id,
        previous_count: earlier.length,
        mood_delta: delta,
        trend: delta === null ? "unknown" : delta > 0.3 ? "improving" : delta < -0.3 ? "worsening" : "stable",
        stress_direction: delta === null ? "unknown" : delta < 0 ? "up" : "down",
        new_emotions: [],
        new_topics: [],
        repeated_triggers: entry.analysis ? entry.analysis.triggers.filter((tr) => earlier.some((j) => j.analysis.triggers.includes(tr))) : [],
        text: "",
      };
    },
  ],
  [
    "GET",
    /^\/ai\/summary$/,
    (s, { query }) => {
      consent(s);
      const days = query.period === "month" ? 30 : 7;
      const entries = s.journal.filter((j) => new Date(j.occurred_at).getTime() >= since(days));
      return {
        period: query.period || "week",
        date_from: dayKey(since(days - 1)),
        date_to: dayKey(new Date()),
        entry_count: entries.length,
        text: entries.length ? "Училището се появява най-често, особено в средата на седмицата. Уикендите изглеждат по-спокойни." : null,
        generated_at: now(),
      };
    },
  ],
  [
    "GET",
    /^\/ai\/recommendations$/,
    (s) => {
      consent(s);
      return {
        crisis: false,
        items: [
          { id: "r1", type: "breathing", text: "Преди контролно опитай 1 минута бавно дишане.", generated_at: now() },
          { id: "r2", type: "study_break", text: "Учи по 25 минути с 5 минути почивка между тях.", generated_at: now() },
          { id: "r3", type: "habit", text: "Лягай по едно и също време в делнични дни.", generated_at: now() },
        ],
      };
    },
  ],

  ["GET", /^\/goals$/, (s) => ({ items: s.goals })],
  [
    "POST",
    /^\/goals$/,
    (s, { body }) => {
      const goal = { id: `g${s.next_id++}`, text: body.text, type: body.type || "goal", due_date: body.due_date || null, status: "active", created_at: now() };
      s.goals.push(goal);
      return goal;
    },
  ],
  [
    "PATCH",
    /^\/goals\/([\w-]+)$/,
    (s, { params, body }) => {
      const goal = s.goals.find((g) => g.id === params[0]);
      if (!goal) throw notFound();
      return Object.assign(goal, body);
    },
  ],

  [
    "POST",
    /^\/ai\/chat$/,
    (s, { body }) => {
      consent(s);
      let convo = s.conversations.find((c) => c.id === body.conversation_id);
      if (!convo) {
        convo = { id: `c${s.next_id++}`, title: body.message.slice(0, 40), created_at: now(), updated_at: now(), messages: [] };
        s.conversations.unshift(convo);
      }
      const crisis = isCrisis(body.message);
      const bg = /[а-я]/i.test(body.message);
      convo.messages.push({ id: `m${s.next_id++}`, role: "user", content: body.message, created_at: now(), crisis });
      const reply = {
        id: `m${s.next_id++}`,
        role: "assistant",
        content: crisis
          ? bg
            ? "Благодаря, че ми каза. Това звучи много тежко и не трябва да го носиш сам. Моля, звънни сега на 116 111 или на 112."
            : "Thank you for telling me. That sounds really heavy and you should not carry it alone. Please call 116 111 or 112 now."
          : bg
            ? "Разбирам. Какво мислиш, че стои най-много зад това чувство?"
            : "I hear you. What do you think is most behind that feeling?",
        created_at: now(),
        crisis,
      };
      convo.messages.push(reply);
      convo.updated_at = now();
      return {
        conversation_id: convo.id,
        reply,
        crisis,
        suggestions: crisis ? [] : [{ type: "breathing", text: bg ? "Да опитаме едно упражнение за дишане" : "Let's try a breathing exercise" }],
      };
    },
  ],
  [
    "GET",
    /^\/ai\/conversations$/,
    (s) => ({
      items: s.conversations.map((c) => ({ id: c.id, title: c.title, created_at: c.created_at, updated_at: c.updated_at, message_count: c.messages.length })),
    }),
  ],
  [
    "GET",
    /^\/ai\/conversations\/([\w-]+)$/,
    (s, { params }) => {
      const c = s.conversations.find((x) => x.id === params[0]);
      if (!c) throw notFound();
      return { ...c, message_count: c.messages.length };
    },
  ],
  [
    "DELETE",
    /^\/ai\/conversations\/([\w-]+)$/,
    (s, { params }) => {
      s.conversations = s.conversations.filter((c) => c.id !== params[0]);
      return { ok: true };
    },
  ],

  [
    "GET",
    /^\/activities$/,
    (s, { query }) => {
      const date = query.date || dayKey(new Date());
      return s.factors[date] || { date, exists: false, ...Object.fromEntries(FACTORS.map((f) => [f, null])), events: [], achievements: [] };
    },
  ],
  [
    "PUT",
    /^\/activities$/,
    (s, { query, body }) => {
      const date = query.date || dayKey(new Date());
      s.factors[date] = { ...body, date, exists: true };
      return s.factors[date];
    },
  ],
  [
    "GET",
    /^\/activities\/range$/,
    (s, { query }) => ({
      date_from: query.from,
      date_to: query.to,
      items: Object.values(s.factors).filter((f) => (!query.from || f.date >= query.from) && (!query.to || f.date <= query.to)),
    }),
  ],

  [
    "GET",
    /^\/stats\/overview$/,
    (s, { query }) => {
      const days = { day: 1, week: 7, month: 30 }[query.period] || 7;
      const items = allItems(s, days);
      let streak = 0;
      while (s.moods.some((m) => dayKey(m.occurred_at) === dayKey(since(streak + 1)))) streak += 1;
      return {
        period: query.period || "week",
        date_from: dayKey(since(days - 1)),
        date_to: dayKey(new Date()),
        entry_count: s.journal.filter((j) => new Date(j.occurred_at).getTime() >= since(days)).length,
        checkin_count: moodsSince(s, days).length,
        avg_mood: items.length ? round(avg(items.map((i) => i.score))) : null,
        top_emotions: emotionCounts(s, items).slice(0, 8),
        top_triggers: triggerMoods(items),
        by_weekday: byWeekday(items),
        streak_days: streak,
      };
    },
  ],
  [
    "GET",
    /^\/stats\/distribution$/,
    (s, { query }) => {
      const days = { day: 1, week: 7, month: 30 }[query.period] || 7;
      const moods = { 1: 0, 2: 0, 3: 0, 4: 0, 5: 0 };
      for (const m of moodsSince(s, days)) moods[m.mood] += 1;
      return { period: query.period || "week", moods, emotions: emotionCounts(s, allItems(s, days)) };
    },
  ],
  [
    "GET",
    /^\/stats\/trend$/,
    (s, { query }) => {
      const days = { day: 7, week: 14, month: 30 }[query.period] || 14;
      return { period: query.period || "week", bucket: "day", points: trendPoints(allItems(s, days), days) };
    },
  ],
  [
    "GET",
    /^\/stats\/compare-weeks$/,
    (s) => {
      const week = (from, to) => {
        const items = allItems(s, to).filter((i) => new Date(i.occurred_at).getTime() < since(from));
        return { week_start: dayKey(since(to - 1)), entry_count: items.length, avg_mood: items.length ? round(avg(items.map((i) => i.score))) : null, top_emotions: emotionCounts(s, items).slice(0, 3) };
      };
      const current = week(0, 7);
      const previous = week(7, 14);
      return { current, previous, mood_delta: current.avg_mood === null || previous.avg_mood === null ? null : round(current.avg_mood - previous.avg_mood) };
    },
  ],
  ["GET", /^\/stats\/correlations$/, (s, { query }) => ({ period: query.period || "month", items: correlations(s) })],

  [
    "GET",
    /^\/moodmap$/,
    (s, { query }) => {
      const days = query.period === "week" ? 7 : 30;
      const items = allItems(s, days);
      const before = allItems(s, days * 2).filter((i) => new Date(i.occurred_at).getTime() < since(days));
      const counts = emotionCounts(s, items);
      const total = counts.reduce((sum, c) => sum + c.count, 0) || 1;
      const previous = new Map(emotionCounts(s, before).map((c) => [c.key, c.count]));
      return {
        period: query.period || "month",
        date_from: dayKey(since(days - 1)),
        date_to: dayKey(new Date()),
        entry_count: items.length,
        wheel: counts.map((c) => ({ ...c, share: round(c.count / total, 3), valence: valenceOf(s, c.key), color: colorOf(s, c.key) })),
        changes: counts.map((c) => ({ key: c.key, current: c.count, previous: previous.get(c.key) || 0, delta: c.count - (previous.get(c.key) || 0) })),
        trend: trendPoints(items, days, days > 7 ? "week" : "day"),
        triggers: triggerMoods(items),
        by_weekday: byWeekday(items),
        activity_links: [
          { factor: "school_work", emotion: "stress", days: 9, note: "more_often" },
          { factor: "sleep_quality", emotion: "tiredness", days: 8, note: "less_often" },
        ],
      };
    },
  ],
  [
    "GET",
    /^\/moodmap\/emotion\/(.+)$/,
    (s, { params }) => {
      const key = decodeURIComponent(params[0]);
      const items = [];
      for (const j of s.journal) {
        const e = j.analysis && j.analysis.emotions.find((x) => x.key === key);
        if (e) items.push({ kind: "journal", id: j.id, occurred_at: j.occurred_at, intensity: e.intensity, title: j.title, excerpt: j.body.slice(0, 140) });
      }
      for (const m of s.moods) {
        const e = m.emotions.find((x) => x.key === key);
        if (e) items.push({ kind: "mood", id: m.id, occurred_at: m.occurred_at, intensity: e.intensity, title: null, excerpt: m.note });
      }
      items.sort((a, b) => (a.occurred_at < b.occurred_at ? 1 : -1));
      return { key, count: items.length, avg_intensity: round(avg(items.map((i) => i.intensity)) || 0, 1), items };
    },
  ],

  ["GET", /^\/notifications\/settings$/, (s) => s.notification_settings],
  ["PATCH", /^\/notifications\/settings$/, (s, { body }) => Object.assign(s.notification_settings, body)],
  ["GET", /^\/notifications$/, (s) => ({ items: s.notifications, unread: s.notifications.filter((n) => !n.read_at).length })],
  [
    "POST",
    /^\/notifications\/([\w-]+)\/read$/,
    (s, { params }) => {
      const n = s.notifications.find((x) => x.id === params[0]);
      if (n) n.read_at = now();
      return { ok: true };
    },
  ],
];

export { isCrisis };
