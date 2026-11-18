"""/api/stats, /api/moodmap and /api/dashboard."""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import Field

from .common import EmotionScore, Period, Schema, StatsPeriod, UtcDateTime
from .journal import JournalListItem
from .moods import MoodOut


class EmotionCount(Schema):
    key: str
    count: int
    avg_intensity: float


class TriggerMood(Schema):
    key: str
    count: int
    avg_mood: float


class WeekdayMood(Schema):
    weekday: int  # 0 = Monday
    avg_mood: float
    count: int


class TrendPoint(Schema):
    start: date  # first day of the bucket
    avg_mood: float | None  # null when the bucket has no entries
    count: int


# ---------- stats ----------


class StatsOverviewOut(Schema):
    """GET /api/stats/overview?period=day|week|month."""

    period: StatsPeriod
    date_from: date
    date_to: date
    entry_count: int  # journal entries
    checkin_count: int  # mood entries
    avg_mood: float | None  # -2..2
    top_emotions: list[EmotionCount]
    top_triggers: list[TriggerMood]
    by_weekday: list[WeekdayMood]
    streak_days: int  # days in a row with at least one entry, up to today


class DistributionOut(Schema):
    """GET /api/stats/distribution: how often each mood value 1-5 was picked."""

    period: StatsPeriod
    moods: dict[int, int]
    emotions: list[EmotionCount]


class TrendOut(Schema):
    """GET /api/stats/trend."""

    period: StatsPeriod
    bucket: Literal["day", "week"]
    points: list[TrendPoint]


class WeekSummary(Schema):
    week_start: date
    entry_count: int
    avg_mood: float | None
    top_emotions: list[EmotionCount]


class CompareWeeksOut(Schema):
    """GET /api/stats/compare-weeks: this week against the one before."""

    current: WeekSummary
    previous: WeekSummary
    mood_delta: float | None


class Correlation(Schema):
    factor: str  # a numeric key from the daily factors
    r: float | None  # -1..1, null when there are too few days
    days: int  # days that have both the factor and a mood
    strength: Literal["none", "weak", "moderate", "strong"]
    direction: Literal["positive", "negative", "none"]


class CorrelationsOut(Schema):
    """GET /api/stats/correlations. An association, never a cause."""

    period: StatsPeriod
    items: list[Correlation]


# ---------- mood map ----------


class WheelSlice(Schema):
    key: str
    count: int
    avg_intensity: float
    share: float  # 0..1 of all emotion mentions
    valence: int
    color: str


class EmotionChange(Schema):
    key: str
    current: int
    previous: int
    delta: int


class ActivityLink(Schema):
    factor: str
    emotion: str
    days: int
    note: Literal["more_often", "less_often"]  # with a high value of the factor


class MoodMapOut(Schema):
    """GET /api/moodmap?period=week|month."""

    period: Period
    date_from: date
    date_to: date
    entry_count: int
    wheel: list[WheelSlice]
    changes: list[EmotionChange]  # against the period before
    trend: list[TrendPoint]
    triggers: list[TriggerMood]
    by_weekday: list[WeekdayMood]
    activity_links: list[ActivityLink]


class EmotionEntry(Schema):
    kind: Literal["journal", "mood"]
    id: UUID
    occurred_at: UtcDateTime
    intensity: int
    excerpt: str | None = None
    title: str | None = None


class EmotionEntriesOut(Schema):
    """GET /api/moodmap/emotion/<key>."""

    key: str
    count: int
    avg_intensity: float
    items: list[EmotionEntry]


# ---------- dashboard ----------


class PeriodSummary(Schema):
    entry_count: int
    checkin_count: int
    avg_mood: float | None
    top_emotions: list[EmotionCount]


class TodayCheckin(Schema):
    done: bool
    entry: MoodOut | None = None


class DashboardOut(Schema):
    """GET /api/dashboard."""

    display_name: str
    greeting: Literal["morning", "afternoon", "evening"]  # the UI translates it
    today: TodayCheckin
    current_mood: list[EmotionScore]  # from the latest entry
    recent_entries: list[JournalListItem]
    week: PeriodSummary
    month: PeriodSummary
    trend: list[TrendPoint]  # last 14 days by day
    motivation: str  # message of the day in the user's language
    ai_consent: bool  # false: the assistant shortcut asks for consent first
    unread_notifications: int
    streak_days: int = 0  # days in a row with a check-in or entry


# ---------- insights ----------


class InsightGroupOut(Schema):
    count: int
    avg_mood: float | None  # 1-5, like a check-in


class InsightEvidenceOut(Schema):
    with_: InsightGroupOut = Field(alias="with", serialization_alias="with")
    without: InsightGroupOut
    label_with: str | None = None
    label_without: str | None = None


class InsightOut(Schema):
    """One insight: an association with its sample size, never a cause."""

    kind: Literal["factor", "weekday", "trigger", "experiment", "activity", "exam_week"]
    subject: str | None = None  # factor key, weekday 0-6 or trigger key
    text: str
    text_source: Literal["model", "template"]
    days: int  # days compared in total
    confidence: Literal["low", "ok", "good"]
    enough_data: bool
    difference: float | None = None  # mood difference on the -2..2 scale; null without enough data
    evidence: InsightEvidenceOut


class InsightsOut(Schema):
    """GET /api/insights, and page_data.insights on /dashboard and /stats."""

    items: list[InsightOut]
    days_needed: int  # per group before a comparison says more than "not enough data yet"
