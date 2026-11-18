"""Pydantic request and response models of the JSON API.

`...In` models are request bodies, `...Query` models are query strings and
`...Out` models are responses. One module per area:

    common         shared pieces, ErrorOut, EmotionScore, Suggestion
    auth           /api/auth, /api/account, /api/privacy
    moods          /api/moods, /api/emotions
    journal        /api/journal and the analysis object
    ai             /api/ai, /api/goals, the assistant
    activities     /api/activities
    stats          /api/stats, /api/moodmap, /api/dashboard
    notifications  /api/notifications
"""

from . import activities, ai, auth, common, journal, moods, notifications, stats

__all__ = [
    "activities",
    "ai",
    "auth",
    "common",
    "journal",
    "moods",
    "notifications",
    "stats",
]
