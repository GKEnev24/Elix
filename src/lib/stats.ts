import { db } from "./db";
import { isEmotionKey, isTriggerKey } from "./emotions";
import type { EmotionKey, TriggerKey } from "./emotions";
import type { StatsDTO } from "./types";

const round2 = (n: number) => Math.round(n * 100) / 100;

// local YYYY-MM-DD
export function dateKey(d: Date): string {
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

// 0 = Monday ... 6 = Sunday
export function weekdayIndex(d: Date): number {
  return (d.getDay() + 6) % 7;
}

export function weekStartKey(d: Date): string {
  const monday = new Date(d.getFullYear(), d.getMonth(), d.getDate());
  monday.setDate(monday.getDate() - weekdayIndex(d));
  return dateKey(monday);
}

class Avg {
  sum = 0;
  count = 0;
  add(value: number) {
    this.sum += value;
    this.count += 1;
  }
  get mean() {
    return this.count === 0 ? 0 : round2(this.sum / this.count);
  }
}

function bucket<K>(map: Map<K, Avg>, key: K): Avg {
  let avg = map.get(key);
  if (!avg) {
    avg = new Avg();
    map.set(key, avg);
  }
  return avg;
}

export function emptyStats(): StatsDTO {
  return {
    totalEntries: 0,
    topEmotions: [],
    byWeekday: Array.from({ length: 7 }, (_, weekday) => ({
      weekday,
      avgMood: 0,
      count: 0,
    })),
    byTrigger: [],
    weeklyTrend: [],
    daily: [],
  };
}

export async function getStats(userId: string, days = 30): Promise<StatsDTO> {
  const now = new Date();
  const since = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  since.setDate(since.getDate() - (days - 1));

  const entries = await db.entry.findMany({
    where: { userId, createdAt: { gte: since } },
    orderBy: { createdAt: "asc" },
    select: {
      createdAt: true,
      moodScore: true,
      emotions: { select: { key: true, intensity: true } },
      triggers: { select: { key: true } },
    },
  });

  const emotions = new Map<EmotionKey, Avg>();
  const triggers = new Map<TriggerKey, Avg>();
  const weekdays = new Map<number, Avg>();
  const weeks = new Map<string, Avg>();
  const daily = new Map<string, Avg>();

  for (const entry of entries) {
    // entries without an analysis have nothing to add to the mood map
    if (entry.moodScore === null) continue;
    const mood = entry.moodScore;

    bucket(weekdays, weekdayIndex(entry.createdAt)).add(mood);
    bucket(weeks, weekStartKey(entry.createdAt)).add(mood);
    bucket(daily, dateKey(entry.createdAt)).add(mood);

    for (const e of entry.emotions) {
      if (isEmotionKey(e.key)) bucket(emotions, e.key).add(e.intensity);
    }
    for (const t of entry.triggers) {
      if (isTriggerKey(t.key)) bucket(triggers, t.key).add(mood);
    }
  }

  return {
    totalEntries: entries.length,
    topEmotions: [...emotions]
      .map(([key, a]) => ({ key, count: a.count, avgIntensity: a.mean }))
      .sort((a, b) => b.count - a.count || b.avgIntensity - a.avgIntensity),
    // always all 7 days so the chart does not have to fill gaps
    byWeekday: Array.from({ length: 7 }, (_, weekday) => {
      const a = weekdays.get(weekday);
      return { weekday, avgMood: a?.mean ?? 0, count: a?.count ?? 0 };
    }),
    byTrigger: [...triggers]
      .map(([key, a]) => ({ key, count: a.count, avgMood: a.mean }))
      .sort((a, b) => b.count - a.count),
    weeklyTrend: [...weeks].map(([weekStart, a]) => ({
      weekStart,
      avgMood: a.mean,
      count: a.count,
    })),
    daily: [...daily].map(([date, a]) => ({
      date,
      avgMood: a.mean,
      count: a.count,
    })),
  };
}
