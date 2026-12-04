"""`flask seed`: the emotion catalogue and a demo user with six weeks of data.

Register it once in the app factory:

    from app.seed import register_cli
    register_cli(app)
"""

from __future__ import annotations

import os
import random
import secrets
from pathlib import Path
from datetime import UTC, date, datetime, time, timedelta

import click
import sqlalchemy as sa
from flask import Flask
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash

from app.models import User
from app.repositories import (
    account,
    chat,
    corrections,
    emotions,
    experiments,
    factors,
    goals,
    journal,
    moods,
    notifications,
    safety,
    school,
    stats,
)
from app.repositories._common import zone

from .entries import GOOD, MIXED, SCHOOL, SLEEP, SUGGESTIONS

DEMO_EMAIL = "demo@elix.local"
DEMO_TZ = "Europe/Sofia"
DAYS = 42

POOLS = {"school": SCHOOL, "sleep": SLEEP, "good": GOOD, "mixed": MIXED}

# what a day of each kind looks like: (low, high) per factor
FACTOR_RANGES = {
    # studying late before tests: school days have short nights too
    "school": {"sleep_hours": (5.0, 6.0), "sleep_quality": (2, 3), "school_work": (4, 5),
               "stress_level": (4, 5), "physical_activity": (0, 20), "social": (2, 3),
               "free_time": (30, 90)},
    "sleep": {"sleep_hours": (4.0, 5.5), "sleep_quality": (1, 2), "school_work": (3, 4),
              "stress_level": (3, 4), "physical_activity": (0, 15), "social": (1, 3),
              "free_time": (30, 90)},
    "good": {"sleep_hours": (8.0, 9.5), "sleep_quality": (4, 5), "school_work": (1, 2),
             "stress_level": (1, 2), "physical_activity": (40, 120), "social": (4, 5),
             "free_time": (180, 360)},
    "mixed": {"sleep_hours": (6.5, 8.0), "sleep_quality": (3, 4), "school_work": (2, 4),
              "stress_level": (2, 3), "physical_activity": (10, 45), "social": (2, 4),
              "free_time": (60, 180)},
}


# the emotions picked at a quick check-in on each kind of day
CHECKIN_EMOTIONS = {
    "school": [
        [("stress", 4), ("anxiety", 3)],
        [("stress", 5)],
        [("anxiety", 4), ("tiredness", 2)],
        [("stress", 3), ("disappointment", 3), ("tiredness", 2)],
    ],
    "sleep": [
        [("tiredness", 5)],
        [("tiredness", 4), ("anger", 2)],
        [("tiredness", 4), ("sadness", 2)],
    ],
    "good": [
        [("joy", 4), ("calm", 3)],
        [("excitement", 4), ("joy", 3)],
        [("calm", 4), ("gratitude", 3)],
        [("pride", 3), ("joy", 3)],
    ],
    "mixed": [
        [("calm", 2), ("anxiety", 2)],
        [("tiredness", 3), ("joy", 2)],
        [("confusion", 3)],
        [("gratitude", 2), ("sadness", 2), ("calm", 2)],
    ],
}


def _checkin_emotions(kind: str, mood: int, rng: random.Random) -> list[tuple[str, int]]:
    """Emotions that fit both the day and the mood the user picked."""
    if mood <= 2:
        kind = kind if kind in ("school", "sleep") else "sleep"
    elif mood >= 4:
        kind = "good"
    else:
        kind = "mixed"
    return [
        (key, min(5, max(1, intensity + rng.choice((0, 0, -1, 1)))))
        for key, intensity in rng.choice(CHECKIN_EMOTIONS[kind])
    ]


def _kind(weekday: int, rng: random.Random) -> str:
    """Some school pressure and short nights midweek, good weekends, the rest mixed or good."""
    r = rng.random()
    if weekday >= 5:
        return "good" if r < 0.9 else "mixed"
    if 1 <= weekday <= 3:
        if r < 0.42:
            return "school"
        if r < 0.68:
            return "sleep"
        return "mixed" if r < 0.86 else "good"
    if weekday == 4:
        return "good" if r < 0.65 else "mixed"
    if r < 0.5:
        return "mixed"
    return "good" if r < 0.75 else "sleep"


def _factors(kind: str, rng: random.Random) -> dict:
    values = {}
    for key, (low, high) in FACTOR_RANGES[kind].items():
        if isinstance(low, float):
            values[key] = round(rng.uniform(low, high) * 2) / 2
        else:
            values[key] = rng.randint(low, high)
    return values


def _analysis(template, rng: random.Random) -> dict:
    locale, _, emotion_list, triggers, stress_factors, topics, reflection, types = template
    return {
        "emotions": [
            # small variation so a repeated text does not look identical in the charts
            {"key": key, "intensity": min(5, max(1, intensity + rng.choice((0, 0, 0, -1, 1))))}
            for key, intensity in emotion_list
        ],
        "triggers": triggers,
        "stress_factors": stress_factors,
        "topics": topics,
        "reflection": reflection,
        "suggestions": [
            {"type": t, "text": rng.choice(SUGGESTIONS[locale][t])} for t in types
        ],
        "crisis": False,
    }


def demo_password() -> tuple[str, bool]:
    """(password, generated). The password comes from DEMO_PASSWORD in .env.

    No password is written in the code: once the app is reachable from other
    computers, a known password would let anyone into the demo account.
    """
    password = os.environ.get("DEMO_PASSWORD", "").strip()
    if password:
        return password, False
    return secrets.token_urlsafe(12), True


STREAK_DAYS = 12
# activity tags are free text in the entry's own language
ACTIVITY_SPORT = {"bg": "спорт", "en": "sport"}


def _correct(session: Session, user_id, entry, user_emotions, trigger_words=None) -> None:
    ai = [(x.emotion.key, x.intensity) for x in entry.ai_emotions]
    journal.set_user_emotions(session, user_id, entry.id, user_emotions)
    corrections.add_emotion_correction(session, user_id, entry.id, ai, user_emotions,
                                       trigger_words=trigger_words)


def _seed_experiments(session: Session, user_id, today: date, rng: random.Random) -> None:
    """A finished experiment with enough days to compare, and one still running."""
    tz = DEMO_TZ
    start, end = today - timedelta(days=34), today - timedelta(days=14)
    walk = experiments.create_experiment(
        session, user_id, title="Разходка след училище",
        action_text="10 минути разходка навън, преди да седна да уча",
        hypothesis="Може би в дните с разходка ще се чувствам по-спокойно.",
        start_date=start, end_date=end, planned_days_per_week=4, status="active",
        from_suggestion=True,
    )
    from app.repositories._common import range_bounds

    daily = {d["date"]: d["avg_mood"]
             for d in stats.daily_mood(session, user_id, *range_bounds(start, end, tz), tz)}
    middle = sorted(daily.values())[len(daily) // 2] if daily else 0
    day = start
    while day <= end:
        # walked more often on the easier days, which is what the result then shows
        better = daily.get(day, middle) >= middle
        experiments.set_experiment_day(session, user_id, walk.id, day,
                                       rng.random() < (0.85 if better else 0.15))
        day += timedelta(days=1)
    experiments.update_experiment(session, user_id, walk.id, status="done")

    phone = experiments.create_experiment(
        session, user_id, title="Телефонът настрана преди сън",
        action_text="Оставям телефона в другата стая 30 минути преди лягане",
        target="sleep_hours", start_date=today - timedelta(days=5),
        end_date=today + timedelta(days=9), planned_days_per_week=5,
    )
    for back, done in ((5, True), (4, False), (3, True), (2, True), (1, False)):
        experiments.set_experiment_day(session, user_id, phone.id, today - timedelta(days=back), done)


def seed_demo_user(
    session: Session, today: date | None = None, password: str | None = None,
    email: str = DEMO_EMAIL, display_name: str = "Алекс",
) -> User:
    """Create the demo user (or a jury account with the same data). The email must be free."""
    rng = random.Random(20261117)
    # separate, so adding check-in emotions did not change the rest of the demo data
    emotion_rng = random.Random(20261118)
    tz = zone(DEMO_TZ)
    today = today or datetime.now(tz).date()
    now = datetime.now(UTC)

    user = User(
        email=email,
        password_hash=generate_password_hash(password or demo_password()[0]),
        display_name=display_name,
        language="bg",
        timezone=DEMO_TZ,
        age_group="15-18",
        avatar_color="#7cc6a4",
    )
    session.add(user)
    session.flush()
    notifications.set_ai_consent(session, user.id, True)
    notifications.get_notification_settings(session, user.id)

    bags: dict[str, list] = {kind: [] for kind in POOLS}

    def take(kind: str):
        if not bags[kind]:
            bags[kind] = rng.sample(POOLS[kind], len(POOLS[kind]))
        return bags[kind].pop()

    def moment(day: date, hour_from: int, hour_to: int) -> datetime:
        local = datetime.combine(
            day, time(rng.randint(hour_from, hour_to), rng.randrange(60)), tzinfo=tz
        )
        latest = now - timedelta(minutes=rng.randint(5, 50))
        # never in the future, but never pushed back into the day before either
        # (just after midnight "a few minutes ago" would be yesterday)
        day_start = datetime.combine(day, time(0), tzinfo=tz).astimezone(UTC)
        return min(local.astimezone(UTC), max(latest, min(day_start + timedelta(minutes=1), now)))

    # separate random sources for the newer parts, so the older demo days stay as they were
    extra_rng = random.Random(20261119)
    # a test on the Thursday of every other week; the three days before it are school-heavy
    test_days = []
    for weeks_ago in (5, 3, 1):
        thursday = today - timedelta(days=today.weekday()) - timedelta(weeks=weeks_ago, days=-3)
        if thursday < today:
            test_days.append(thursday)
    before_test = {t - timedelta(days=i) for t in test_days for i in (1, 2, 3)}

    for days_ago in range(DAYS - 1, -1, -1):
        day = today - timedelta(days=days_ago)
        kind = _kind(day.weekday(), rng)
        if day in before_test or day in test_days:
            kind = "school"
        values = _factors(kind, rng)
        if day in test_days:
            values["exam_period"] = "exam" if day == test_days[0] else "test"
        if kind == "good" and rng.random() < 0.3:
            values["achievements"] = ["Свърших всичко, което си бях планирал"]
        if kind == "school" and rng.random() < 0.4:
            values["events"] = ["Контролно"]
        factors.upsert_factors(session, user.id, day, values)

        # a few days without a journal entry look more real, the latest days stay filled
        if days_ago <= 2 or rng.random() > 0.1:
            template = take(kind)
            entry = journal.create_entry(
                session,
                user.id,
                body=template[1],
                locale=template[0],
                occurred_at=moment(day, 16, 21),
                activity_tags=([ACTIVITY_SPORT[template[0]]]
                               if kind == "good" and rng.random() < 0.4 else []),
            )
            entry = journal.save_analysis(session, user.id, entry.id, _analysis(template, rng))
            score = entry.mood_score
        else:
            score = {"school": -1.5, "sleep": -1.2, "good": 1.6, "mixed": 0.0}[kind]

        # check-ins most days; every day of the last 12 (a 12-day streak), none the day before
        wanted = rng.random() < 0.8
        if days_ago < STREAK_DAYS or (days_ago != STREAK_DAYS and wanted):
            # a little brighter than the entry's own score: a hard day is "bad", rarely "very bad"
            mood = min(5, max(1, round(score + 3.5 + rng.uniform(-0.4, 0.4))))
            source = "quick" if extra_rng.random() < 0.7 else "full"
            picked = _checkin_emotions(kind, mood, emotion_rng)
            moods.create_mood(
                session,
                user.id,
                mood=mood,
                emotions=picked[:3] if source == "quick" else picked,
                occurred_at=moment(day, 7, 14),
                source=source,
            )

    # the user corrected the AI a few times, to show both versions side by side and to
    # give the corrections memory something to learn from
    corrected, _ = journal.list_entries(session, user.id, emotion="disappointment", limit=1)
    if corrected:
        _correct(session, user.id, corrected[0], [("disappointment", 3), ("anger", 2)])
    angry, _ = journal.list_entries(session, user.id, emotion="anger", limit=6)
    # "anger" swapped for a feeling the AI did not already list, so it is a real replacement
    for entry in [e for e in angry if any(x.emotion.key == "anger" for x in e.ai_emotions)][:2]:
        keys = {x.emotion.key for x in entry.ai_emotions}
        instead = next(k for k in ("disappointment", "stress", "sadness", "tiredness") if k not in keys)
        changed = [(x.emotion.key, x.intensity) for x in entry.ai_emotions if x.emotion.key != "anger"]
        _correct(session, user.id, entry, changed + [(instead, 3)], trigger_words=["яд ме е"])

    for test in test_days:
        school.create_event(session, user.id, day=test, kind="exam" if test == test_days[0] else "test",
                            title="Изпит по математика" if test == test_days[0] else "Контролно по химия")
    school.create_event(session, user.id, day=today + timedelta(days=5), kind="test",
                        title="Контролно по история")
    school.create_event(session, user.id, day=today + timedelta(days=9), kind="deadline",
                        title="Проект по биология", note="Предаване до 18:00")

    _seed_experiments(session, user.id, today, extra_rng)

    safety.save_plan(session, user.id, {
        "warning_signs": ["Не мога да заспя", "Искам да съм сам"],
        "coping": ["Дишане 1 минута", "Любима музика", "Разходка навън"],
        "distractions": ["Тренировка", "Баба и дядо"],
        "contacts": [{"name": "Мама", "phone": ""}, {"name": "Училищен психолог", "phone": ""}],
        "reasons": ["Семейството ми", "Приятелите ми", "Баскетболът"],
    })
    emotions.create_custom_emotion(session, user.id, label="носталгия", valence=-1)
    goals.create_goal(session, user.id, text="Лягам преди 23:00 през учебните дни", type="habit")
    goals.create_goal(session, user.id, text="Уча по математика по 25 минути всеки ден",
                      type="time_management", due_date=today + timedelta(days=7))
    done = goals.create_goal(session, user.id, text="Разходка навън три пъти тази седмица",
                             type="habit")
    goals.update_goal(session, user.id, done.id, status="done")
    goals.add_recommendations(session, user.id, [
        ("habit", "Забелязва се, че след по-дълъг сън дните ти са по-леки. "
                  "Опитай да лягаш по-рано преди контролно."),
        ("study_break", "В средата на седмицата напрежението се трупа. "
                        "Кратки почивки по време на учене могат да помогнат."),
    ])
    conversation = chat.create_conversation(session, user.id)
    chat.add_message(session, user.id, conversation.id, role="user",
                     content="Защо в сряда винаги ми е най-тежко?")
    chat.add_message(session, user.id, conversation.id, role="assistant",
                     content="В записите ти сряда често съвпада с контролни и по-малко сън. "
                             "Това може да е част от причината. Какво обикновено се случва "
                             "във вторник вечер?")
    notifications.create_notification(session, user.id, type="weekly_summary",
                                      text="Седмичното ти обобщение е готово.")
    session.flush()
    return user


def demo_wanted(production: bool, flag: bool) -> bool:
    """Development always gets the demo user; production only when asked for."""
    if not production:
        return True
    return flag or os.environ.get("ELIX_ENABLE_DEMO", "").strip().lower() in {
        "1", "true", "yes", "on"}


def run_seed(session: Session, reset_demo: bool = False, with_demo: bool = True) -> dict:
    """Idempotent: adds what is missing. Returns what it did.

    "generated_password" is set only when a random demo password was made up
    (no DEMO_PASSWORD in the environment); it is shown once and stored nowhere.
    With with_demo=False only the emotion catalogue is seeded and an existing
    demo user is left alone.
    """
    added = emotions.ensure_builtin_emotions(session)
    if not with_demo:
        session.commit()
        return {"emotions_added": added, "demo_created": False, "generated_password": None,
                "demo_skipped": True}
    demo_id = session.scalar(sa.select(User.id).where(User.email == DEMO_EMAIL))

    if demo_id is not None and reset_demo:
        account.delete_user(session, demo_id)
        demo_id = None

    created = demo_id is None
    generated = None
    if created:
        password, was_generated = demo_password()
        seed_demo_user(session, password=password)
        generated = password if was_generated else None
    session.commit()
    return {"emotions_added": added, "demo_created": created, "generated_password": generated,
            "demo_skipped": False}


def set_demo_password(session: Session, password: str) -> bool:
    """Change the demo account's password without rebuilding its data."""
    user = session.scalar(sa.select(User).where(User.email == DEMO_EMAIL))
    if user is None:
        return False
    user.password_hash = generate_password_hash(password)
    session.commit()
    return True


# ------------------------------------------------------------------ jury accounts

JURY_DOMAIN = "elix.example"  # reserved for examples (RFC 2606), never a real mailbox
JURY_COUNT = 3
JURY_NAMES = ("Жури 1", "Жури 2", "Жури 3", "Жури 4", "Жури 5")
# git-ignored; the only place the generated passwords are written
JURY_FILE = Path(__file__).resolve().parents[2] / "submission" / "jury-accounts.txt"


def jury_email(number: int) -> str:
    return f"jury{number}@{JURY_DOMAIN}"


def seed_jury(session: Session, count: int = JURY_COUNT, reset: bool = False) -> list[tuple[str, str]]:
    """Create the jury accounts that do not exist yet; with reset, rebuild all of them.

    Each gets the full demo data (six weeks, experiments, insights, streak) and
    a new random password. Works in production too: these are ordinary user
    accounts, the only role Elix has. Returns [(email, password)] for the
    accounts created now; existing ones keep their password and are not listed.
    """
    if not 1 <= count <= len(JURY_NAMES):
        raise ValueError(f"count must be 1..{len(JURY_NAMES)}")
    emotions.ensure_builtin_emotions(session)
    created = []
    for number in range(1, count + 1):
        email = jury_email(number)
        existing = session.scalar(sa.select(User.id).where(User.email == email))
        if existing is not None and not reset:
            continue
        if existing is not None:
            account.delete_user(session, existing)
        password = secrets.token_urlsafe(16)
        seed_demo_user(session, password=password, email=email,
                       display_name=JURY_NAMES[number - 1])
        created.append((email, password))
    session.commit()
    return created


def write_jury_file(accounts: list[tuple[str, str]], path: Path | None = None) -> Path:
    """Write the new passwords to the git-ignored file, replacing the lines of
    accounts that were rebuilt and keeping the others."""
    path = path or JURY_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "@" in line and not line.startswith("#"):
                lines[line.split()[0]] = line
    for email, password in accounts:
        lines[email] = f"{email}  {password}"
    header = [
        "# Elix jury test accounts: ordinary user accounts with sample data.",
        "# Created by `flask seed --jury`. Do not commit this file; it is git-ignored.",
        "",
    ]
    path.write_text("\n".join(header + [lines[k] for k in sorted(lines)]) + "\n", encoding="utf-8")
    return path


def register_cli(app: Flask) -> None:
    @app.cli.command("seed")
    @click.option("--reset-demo", is_flag=True, help="Delete the demo user and build it again.")
    @click.option("--with-demo", is_flag=True,
                  help="In production, create the demo user too (also ELIX_ENABLE_DEMO=1).")
    @click.option("--jury", "jury", is_flag=True,
                  help="Also create the jury test accounts (any mode, production included).")
    @click.option("--reset-jury", is_flag=True,
                  help="Rebuild the jury accounts with new passwords.")
    @click.option("--jury-count", default=JURY_COUNT, show_default=True,
                  help="How many jury accounts.")
    def seed(reset_demo: bool, with_demo: bool, jury: bool, reset_jury: bool,
             jury_count: int) -> None:
        """Fill the emotion catalogue and create the demo user (and jury accounts)."""
        from flask import current_app

        from app.extensions import db

        if jury or reset_jury:
            accounts = seed_jury(db.session, jury_count, reset=reset_jury)
            if accounts:
                path = write_jury_file(accounts)
                click.echo("Jury accounts (passwords shown only now, also saved to "
                           f"{path}, which git ignores):")
                for email, password in accounts:
                    click.echo(f"  {email}  {password}")
            else:
                click.echo("Jury accounts already exist (use --reset-jury for new passwords).")

        wanted = demo_wanted(bool(current_app.config.get("PRODUCTION")), with_demo or reset_demo)
        result = run_seed(db.session, reset_demo=reset_demo, with_demo=wanted)
        click.echo(f"Emotions added: {result['emotions_added']}")
        if result["demo_skipped"]:
            click.echo("Production mode: demo user skipped (use --with-demo to create it).")
        elif result["demo_created"]:
            click.echo(f"Demo user ready: {DEMO_EMAIL}")
            if result["generated_password"]:
                click.echo(
                    f"No DEMO_PASSWORD in .env, so a random one was set: "
                    f"{result['generated_password']}  (shown only now)"
                )
        else:
            click.echo("Demo user already exists (use --reset-demo to rebuild it).")

    @app.cli.command("set-demo-password")
    def set_demo_password_command() -> None:
        """Give the demo account the DEMO_PASSWORD from .env, keeping its data."""
        from app.extensions import db

        password, generated = demo_password()
        if generated:
            raise click.ClickException("Set DEMO_PASSWORD in .env first.")
        if not set_demo_password(db.session, password):
            raise click.ClickException("No demo user yet, run flask seed.")
        click.echo(f"Demo password updated for {DEMO_EMAIL}.")
