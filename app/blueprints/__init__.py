from . import (
    account,
    activities,
    ai_routes,
    auth,
    journal,
    moodmap,
    moods,
    notifications,
    pages,
    privacy,
    reports,
    stats,
)

ALL_BLUEPRINTS = [
    pages.bp,
    auth.bp,
    account.bp,
    privacy.bp,
    moods.bp,
    journal.bp,
    activities.bp,
    stats.bp,
    moodmap.bp,
    reports.bp,
    notifications.bp,
    ai_routes.bp,
]
