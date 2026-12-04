# Elix – База данни / Database

PostgreSQL 18 чрез SQLAlchemy 2 и Flask-Migrate (Alembic). Схемата се създава само с миграции (`flask db upgrade`); тестовете минават и върху SQLite в паметта.

PostgreSQL 18 through SQLAlchemy 2 and Flask-Migrate (Alembic). The schema is created only by migrations (`flask db upgrade`); the tests also run on in-memory SQLite.

## Схема / Schema (22 tables)

Every table except `users` belongs to one user: it has a `user_id` (or a parent row that has one) with `ON DELETE CASCADE`, so deleting an account removes everything. Every query in `app/repositories/` filters by the signed-in user's id.

| Area | Tables | Notes |
|---|---|---|
| Accounts | `users`, `password_reset_tokens`, `privacy_settings`, `notification_settings` | email unique and lower-case; only password, reset-token and PIN *hashes* are stored; AI consent is off by default |
| Emotions | `emotions` | the 14 built-in emotions (`owner_user_id` null) and each user's own; valence −2..2 |
| Check-ins | `mood_entries`, `mood_entry_emotions` | mood 1–5, `source` quick/full, intensity 1–5 |
| Journal (retired) | `journal_entries`, `journal_entry_emotions`, `journal_entry_triggers`, `journal_tags` | The journal was removed from the app; the tables stay so older data is not lost and are included in export and account deletion |
| Corrections memory | `emotion_corrections` | what the user changed in the AI's emotions, used as hints |
| Daily factors | `daily_factors` | one row per user per day: sleep, school load, activity, social, free time, stress, exam period |
| School life | `school_events` | tests, exams, matura, deadlines |
| Experiments | `experiments`, `experiment_days` | window, target (mood or a factor), done/not done per day |
| Goals and suggestions | `goals`, `recommendations` | |
| Assistant | `conversations`, `chat_messages` | the assistant's note per reply in `log` (JSONB) |
| Notifications | `notifications` | in-app reminders |
| AI results | `ai_cache` | last summary / suggestions / insight wording per user and language, with the input hash, so pages never wait for the model; deleted when AI consent is withdrawn |

Rules enforced by the database itself: check constraints on every range and every allowed value (mood, intensity, valence, statuses, kinds, locales), unique `(user_id, date)` for daily factors, unique `(user_id, kind, locale)` for AI results, and indexes on `(user_id, occurred_at DESC)` for check-ins and journal entries.

Migrations (in `migrations/versions/`):

| Revision | What it adds |
|---|---|
| `3945214443a2` | initial schema |
| `5cf3bc98b874` | AI result cache; planner setting for SSD storage (`random_page_cost = 1.1`) |
| `e2f54169336c` | assistant note (`log`) on chat messages |
| `1c8b28e4d7e5` | experiments, school events, corrections memory, quick check-ins, exam period, app-lock PIN |

## Роли / Roles

- `elix_app` – the role the application connects as (`DATABASE_URL`): may log in only to `elix`, read and write rows, nothing else (no table changes, no other databases). Created with `migrations/sql/app_role.sql`.
- `postgres` – the superuser, used only for migrations (`MIGRATION_DATABASE_URL`) and tests.
- PostgreSQL listens on `localhost` only; logins need a password (scram-sha-256). Passwords live only in the git-ignored `.env`.

```
psql -h localhost -U postgres -d elix -v app_password='NEW_APP_PASSWORD' -f migrations/sql/app_role.sql
```

## Резервно копие и възстановяване / Backup and restore

Backup (a single compressed file; run as the superuser):

```
pg_dump -h localhost -U postgres -d elix -Fc -f elix-YYYY-MM-DD.dump
```

Restore into an empty database:

```
createdb -h localhost -U postgres elix_restore
pg_restore -h localhost -U postgres -d elix_restore --no-owner elix-YYYY-MM-DD.dump
```

Restore over the existing database (removes what is there first):

```
pg_restore -h localhost -U postgres -d elix --clean --if-exists --no-owner elix-YYYY-MM-DD.dump
```

After a restore, run `psql ... -f migrations/sql/app_role.sql` again so `elix_app` has its rights, then `flask db upgrade` (nothing to do if the backup is current) and `flask db check`.

A dump contains every user's private notes. Keep it on the same computer or on an encrypted drive, never in the repository.

## Тестови данни / Sample data

- `flask seed` – the emotion catalogue, plus the demo user `demo@elix.local` (development only, or with `--with-demo`; password from `DEMO_PASSWORD` in `.env`).
- `flask seed --jury` – three jury accounts `jury1..3@elix.example` with the same six weeks of sample data, in any mode including production. Passwords are random, printed once and written only to the git-ignored `submission/jury-accounts.txt`. `--reset-jury` makes new ones.

The sample data shows: school as the most common trigger; lower mood midweek, better weekends; less sleep and more stress on worse days; lower mood and more stress in the week before a test; a finished experiment with enough days to compare and one still running; a 12-day check-in streak.
