// Stand-in for /api while the real endpoints are being built. It keeps its
// data in localStorage and answers in the same shapes as app/schemas.
// Switched on and off by USE_MOCK in api.js.

import { ApiError } from "./errors.js";
import { EMOTIONS, EMOTION_COLORS, moodScore } from "./emotions.js";
import { MORE_ROUTES, fakeAnalysis, isCrisis, upgrade } from "./mock-more.js";

const KEY = "elix_mock_v2";

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY));
    if (saved && typeof saved === "object" && !saved.reset) return upgrade(saved);
  } catch {
    /* start fresh below */
  }
  return upgrade(seed());
}

function save(state) {
  try {
    localStorage.setItem(KEY, JSON.stringify(state));
  } catch {
    /* without storage the data simply lasts for one page view */
  }
}

function daysAgo(days, hour = 18) {
  const date = new Date();
  date.setDate(date.getDate() - days);
  date.setHours(hour, 0, 0, 0);
  return date.toISOString();
}

function dayKey(value) {
  const d = new Date(value);
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function seed() {
  const journal = [
    {
      id: "j3",
      title: "Контролното по математика",
      body: "Мислех, че съм готов, но се обърках на последните задачи.",
      occurred_at: daysAgo(1),
      emotions: [
        { key: "disappointment", intensity: 4 },
        { key: "stress", intensity: 3 },
      ],
      triggers: ["school"],
    },
    {
      id: "j2",
      title: "Разходка с Мими",
      body: "Говорихме дълго и ми олекна.",
      occurred_at: daysAgo(3),
      emotions: [
        { key: "calm", intensity: 4 },
        { key: "gratitude", intensity: 3 },
      ],
      triggers: ["friends"],
    },
    {
      id: "j1",
      title: "Late night",
      body: "Could not fall asleep, kept thinking about the week ahead.",
      occurred_at: daysAgo(5, 23),
      emotions: [
        { key: "anxiety", intensity: 3 },
        { key: "tiredness", intensity: 4 },
      ],
      triggers: ["sleep", "future"],
    },
  ].map((entry) => ({
    ...entry,
    locale: "bg",
    emotion_tags: [],
    activity_tags: [],
    created_at: entry.occurred_at,
    updated_at: entry.occurred_at,
    ai_status: "ok",
    analysis: analysisFor(entry.emotions, entry.triggers),
  }));

  const picks = [
    [2, "stress"],
    [4, "calm"],
    [4, "joy"],
    [2, "anxiety"],
    [3, "tiredness"],
    [5, "joy"],
    [3, "calm"],
    [2, "stress"],
  ];
  const moods = picks.map(([mood, key], index) =>
    moodItem(`m${index}`, mood, [{ key, intensity: 3 }], "", daysAgo(index + 1, 20)),
  );

  return {
    user: null,
    profile: {
      id: "u1",
      email: "demo@elix.local",
      display_name: "Алекс",
      language: "bg",
      timezone: "Europe/Sofia",
      ai_consent: true,
      created_at: daysAgo(40),
    },
    privacy: { ai_consent: true, profile_visibility: "private", analytics_opt_in: false },
    journal,
    moods,
    custom_emotions: [],
    notifications: [],
    next_id: 100,
  };
}

function moodItem(id, mood, emotions, note, occurredAt) {
  return {
    id,
    mood,
    emotions,
    note: note || null,
    occurred_at: occurredAt,
    mood_score: moodScore(emotions),
    crisis: isCrisis(note),
  };
}

function analysisFor(emotions, triggers) {
  return {
    emotions,
    triggers,
    stress_factors: [],
    topics: [],
    mood_score: moodScore(emotions),
    reflection: "",
    suggestions: [{ type: "breathing", text: "" }],
    crisis: false,
    disclaimer_shown: true,
  };
}

function listItem(entry) {
  return {
    id: entry.id,
    title: entry.title,
    excerpt: entry.body.slice(0, 160),
    occurred_at: entry.occurred_at,
    emotion_tags: entry.emotion_tags,
    activity_tags: entry.activity_tags,
    emotions: entry.analysis ? entry.analysis.emotions : [],
    mood_score: entry.analysis ? entry.analysis.mood_score : null,
    ai_status: entry.ai_status,
    crisis: Boolean(entry.analysis && entry.analysis.crisis),
  };
}

function summary(moods, journal, days) {
  const since = Date.now() - days * 86400000;
  const recent = moods.filter((m) => new Date(m.occurred_at).getTime() >= since);
  const counts = {};
  for (const m of recent) for (const e of m.emotions) counts[e.key] = (counts[e.key] || 0) + 1;
  return {
    entry_count: journal.filter((j) => new Date(j.occurred_at).getTime() >= since).length,
    checkin_count: recent.length,
    avg_mood: recent.length
      ? Math.round((recent.reduce((sum, m) => sum + m.mood_score, 0) / recent.length) * 100) / 100
      : null,
    top_emotions: Object.entries(counts)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 3)
      .map(([key, count]) => ({ key, count, avg_intensity: 3 })),
  };
}

function trend(moods) {
  const points = [];
  for (let back = 13; back >= 0; back -= 1) {
    const key = dayKey(daysAgo(back));
    const day = moods.filter((m) => dayKey(m.occurred_at) === key);
    points.push({
      start: key,
      avg_mood: day.length ? day.reduce((sum, m) => sum + m.mood_score, 0) / day.length : null,
      count: day.length,
    });
  }
  return points;
}

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const notFound = () => new ApiError(404, "not_found", "");

const byId = (list, id) => {
  const item = list.find((x) => x.id === id);
  if (!item) throw notFound();
  return item;
};

// [method, pattern, handler(state, { params, query, body }), open to visitors]
const ROUTES = [
  ["GET", /^\/auth\/me$/, (s) => ({ user: s.user || s.profile }), true],
  [
    "POST",
    /^\/auth\/login$/,
    (s, { body }) => {
      // any password of 8 or more characters signs in; "wrong" shows the error
      if (!body.password || body.password.length < 8 || body.password.startsWith("wrong")) {
        throw new ApiError(401, "invalid_credentials", "");
      }
      s.user = { ...s.profile, email: body.email };
      return { user: s.user };
    },
    true,
  ],
  [
    "POST",
    /^\/auth\/register$/,
    (s, { body }) => {
      if (body.email === "taken@elix.local") throw new ApiError(409, "email_taken", "");
      Object.assign(s.profile, { email: body.email, display_name: body.display_name });
      s.user = { ...s.profile };
      return { user: s.user };
    },
    true,
  ],
  [
    "POST",
    /^\/auth\/logout$/,
    (s) => {
      s.user = null;
      return { ok: true };
    },
    true,
  ],
  ["POST", /^\/auth\/forgot-password$/, () => ({ ok: true }), true],
  [
    "POST",
    /^\/auth\/reset-password$/,
    (s, { body }) => {
      if (!body.token || body.token.length < 10) throw new ApiError(400, "invalid_token", "");
      return { ok: true };
    },
    true,
  ],

  ["GET", /^\/privacy$/, (s) => s.privacy],
  ["PATCH", /^\/privacy$/, (s, { body }) => {
    if (body.ai_consent && !s.privacy.ai_consent) s.privacy.consent_at = new Date().toISOString();
    if (body.ai_consent === false) s.privacy.consent_at = null;
    return Object.assign(s.privacy, body);
  }],

  [
    "GET",
    /^\/emotions$/,
    (s) => ({
      items: [
        ...Object.keys(EMOTIONS).map((key) => ({
          key,
          valence: EMOTIONS[key],
          color: EMOTION_COLORS[key],
          is_builtin: true,
        })),
        ...s.custom_emotions,
      ],
    }),
  ],
  [
    "POST",
    /^\/emotions$/,
    (s, { body }) => {
      const id = `e${s.next_id++}`;
      const item = {
        id,
        key: `custom:${id}`,
        name: String(body.name || "").slice(0, 40),
        valence: Number(body.valence) || 0,
        color: body.color || "#8a94a6",
        is_builtin: false,
      };
      s.custom_emotions.push(item);
      return item;
    },
  ],
  [
    "DELETE",
    /^\/emotions\/([\w-]+)$/,
    (s, { params }) => {
      s.custom_emotions = s.custom_emotions.filter((e) => e.id !== params[0]);
      return { ok: true };
    },
  ],

  [
    "GET",
    /^\/moods$/,
    (s, { query }) => ({
      items: s.moods.filter(
        (m) =>
          (!query.emotion || m.emotions.some((e) => e.key === query.emotion)) &&
          (!query.from || m.occurred_at.slice(0, 10) >= query.from) &&
          (!query.to || m.occurred_at.slice(0, 10) <= query.to),
      ),
      next_cursor: null,
    }),
  ],
  [
    "POST",
    /^\/moods$/,
    (s, { body }) => {
      const item = moodItem(
        `m${s.next_id++}`,
        body.mood,
        body.emotions || [],
        body.note,
        body.occurred_at || new Date().toISOString(),
      );
      s.moods.unshift(item);
      return item;
    },
  ],
  [
    "PATCH",
    /^\/moods\/([\w-]+)$/,
    (s, { params, body }) => {
      const item = Object.assign(byId(s.moods, params[0]), body);
      item.mood_score = moodScore(item.emotions);
      return item;
    },
  ],
  [
    "DELETE",
    /^\/moods\/([\w-]+)$/,
    (s, { params }) => {
      s.moods = s.moods.filter((m) => m.id !== params[0]);
      return { ok: true };
    },
  ],

  [
    "GET",
    /^\/journal$/,
    (s, { query }) => {
      const q = ((query && query.q) || "").toLowerCase();
      const day = (v) => String(v).slice(0, 10);
      const items = s.journal.filter(
        (e) =>
          (!q || (e.title || "").toLowerCase().includes(q) || e.body.toLowerCase().includes(q)) &&
          (!query.from || day(e.occurred_at) >= query.from) &&
          (!query.to || day(e.occurred_at) <= query.to) &&
          (!query.emotion || e.emotion_tags.includes(query.emotion) || (e.analysis && e.analysis.emotions.some((x) => x.key === query.emotion))) &&
          (!query.activity || e.activity_tags.some((a) => a.toLowerCase().includes(query.activity.toLowerCase()))),
      );
      return { items: items.map(listItem), next_cursor: null };
    },
  ],
  [
    "POST",
    /^\/journal$/,
    (s, { body }) => {
      const now = new Date().toISOString();
      const analysis = fakeAnalysis(body.body);
      const item = {
        id: `j${s.next_id++}`,
        title: body.title || null,
        body: body.body || "",
        locale: "bg",
        occurred_at: body.occurred_at || now,
        created_at: now,
        updated_at: now,
        emotion_tags: body.emotion_tags || [],
        activity_tags: body.activity_tags || [],
        ai_status: s.privacy.ai_consent ? "ok" : "none",
        analysis: s.privacy.ai_consent ? analysis : null,
      };
      s.journal.unshift(item);
      return item;
    },
  ],
  ["GET", /^\/journal\/([\w-]+)$/, (s, { params }) => byId(s.journal, params[0])],
  [
    "PATCH",
    /^\/journal\/([\w-]+)$/,
    (s, { params, body }) =>
      Object.assign(byId(s.journal, params[0]), body, { updated_at: new Date().toISOString() }),
  ],
  [
    "DELETE",
    /^\/journal\/([\w-]+)$/,
    (s, { params }) => {
      s.journal = s.journal.filter((e) => e.id !== params[0]);
      return { ok: true };
    },
  ],

  [
    "GET",
    /^\/dashboard$/,
    (s) => {
      const hour = new Date().getHours();
      const today = dayKey(new Date());
      const entry = s.moods.find((m) => dayKey(m.occurred_at) === today) || null;
      return {
        display_name: s.profile.display_name,
        greeting: hour < 12 ? "morning" : hour < 18 ? "afternoon" : "evening",
        today: { done: Boolean(entry), entry },
        current_mood: s.moods[0] ? s.moods[0].emotions : [],
        recent_entries: s.journal.slice(0, 3).map(listItem),
        week: summary(s.moods, s.journal, 7),
        month: summary(s.moods, s.journal, 30),
        trend: trend(s.moods),
        motivation: "Малките стъпки също са стъпки.",
        ai_consent: s.privacy.ai_consent,
        unread_notifications: 0,
      };
    },
  ],

  ["GET", /^\/notifications\/due$/, () => ({ items: [] })],
  ...MORE_ROUTES,
];

export async function mockRequest(method, path, { query, body } = {}) {
  await wait(250);
  const state = load();
  for (const [routeMethod, pattern, handler, open] of ROUTES) {
    if (routeMethod !== method) continue;
    const match = pattern.exec(path);
    if (!match) continue;
    // the pages themselves are guarded by the server, so the mock treats
    // everyone on a signed-in page as the demo user
    if (!open && !state.user) state.user = { ...state.profile };
    const result = handler(state, { params: match.slice(1), query: query || {}, body: body || {} });
    save(state);
    // hand back a copy, as a real response would be
    return result === null || result === undefined ? null : JSON.parse(JSON.stringify(result));
  }
  throw notFound();
}

export function resetMock() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    /* nothing to clear */
  }
}
