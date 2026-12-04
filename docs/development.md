# Разработка · Development

[Български](#български) · [English](#english)

---

## Български

### PostgreSQL на Windows без инсталация

Ако PostgreSQL е разархивиран в папка (portable версия), а не инсталиран като услуга:

```bash
cd <папката на PostgreSQL>\bin
initdb -D <папка за данните> -U postgres -E UTF8 -A scram-sha-256 -W
pg_ctl -D <папка за данните> -l postgres.log start
createdb -U postgres elix
```

`initdb` се пуска само веднъж. След рестарт на компютъра стига `pg_ctl ... start`, а за спиране `pg_ctl -D <папка за данните> stop`.

### База данни и пароли

- Ролята на приложението се създава веднъж, като суперпотребител (може да се пуска отново без вреда; ролята може само да влиза в `elix` и да чете и пише редове):

  ```bash
  psql -h localhost -U postgres -d elix -v app_password='NEW_APP_PASSWORD' -f migrations/sql/app_role.sql
  ```

- Смяна на паролата на ролята на приложението: пусни същата команда с новата парола, сложи я в `DATABASE_URL` в `.env` и рестартирай приложението.
- Смяна на паролата на суперпотребителя: `psql -h localhost -U postgres -d elix`, после `ALTER USER postgres PASSWORD 'NEW_PASSWORD';` и `\q`, после обнови `MIGRATION_DATABASE_URL` в `.env`.
- Смяна на демо паролата: задай `DEMO_PASSWORD` в `.env` и пусни `flask set-demo-password`.
- `.env` никога не се качва в git. PostgreSQL слуша само на `localhost`; в рутера се пренасочва само портът на уеб приложението, никога 5432.
- Тестовете създават таблици, затова `TEST_DATABASE_URL` сочи към `elix_test` със суперпотребителя.

### Настройки (`.env`)

| Променлива | Значение |
|---|---|
| `SECRET_KEY` | Таен ключ за сесиите, дълъг случаен низ |
| `DATABASE_URL` | Връзка към PostgreSQL с ролята на приложението |
| `MIGRATION_DATABASE_URL` | Връзка със суперпотребителя, само за `flask db upgrade` |
| `DEMO_PASSWORD` | Парола на демо профила |
| `OLLAMA_URL` | Адрес на Ollama |
| `OLLAMA_MODEL` | Име на модела в Ollama |
| `APP_ENV` | `production` включва защитените бисквитки (нужен е HTTPS) |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` | По желание, SMTP за писмата с нова парола. Без `MAIL_SERVER` връзката се изписва в конзолата на сървъра |
| `SCHEDULER_ENABLED` | `1` пуска напомнянията и без отворен браузър |

### Команди

| Команда | Действие |
|---|---|
| `flask run` | Стартира приложението за разработка |
| `flask db upgrade` | Създава или обновява таблиците |
| `flask seed` | Зарежда емоциите и демо данните |
| `pytest` | Пуска тестовете |

### Структура

```
app/blueprints/   маршрути на страниците и на JSON API
app/schemas/      форма на заявките и отговорите
app/services/     логика, PDF отчети и имейли
app/models/       таблици на базата данни
app/repositories/ заявки към базата
app/ai/           всичко свързано с модела
app/templates/    страници
app/static/       стилове, скриптове и изображения
app/i18n/         преводи (bg и en)
migrations/       миграции на базата
tests/            тестове
```

---

## English

### PostgreSQL on Windows without an installer

If PostgreSQL is unpacked into a folder (portable version) instead of installed as a service:

```bash
cd <PostgreSQL folder>\bin
initdb -D <data folder> -U postgres -E UTF8 -A scram-sha-256 -W
pg_ctl -D <data folder> -l postgres.log start
createdb -U postgres elix
```

`initdb` runs only once. After a restart of the computer `pg_ctl ... start` is enough; to stop it use `pg_ctl -D <data folder> stop`.

### Database setup and passwords

- Create the app role once, as the superuser (safe to run again; the app role may log in to `elix` only, read and write rows, and nothing else):

  ```bash
  psql -h localhost -U postgres -d elix -v app_password='NEW_APP_PASSWORD' -f migrations/sql/app_role.sql
  ```

- Change the app role password: run the same command with the new password, then put it in `DATABASE_URL` in `.env` and restart the app.
- Change the superuser password: `psql -h localhost -U postgres -d elix`, then `ALTER USER postgres PASSWORD 'NEW_PASSWORD';` and `\q`, then update `MIGRATION_DATABASE_URL` in `.env`.
- Change the demo password: set `DEMO_PASSWORD` in `.env` and run `flask set-demo-password`.
- Never commit `.env`. PostgreSQL listens on localhost only; port-forward only the web app's port, never 5432.
- The tests create tables, so point `TEST_DATABASE_URL` at `elix_test` with the superuser.

### Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `SECRET_KEY` | Secret key for the sessions, a long random string |
| `DATABASE_URL` | PostgreSQL connection as the app role |
| `MIGRATION_DATABASE_URL` | Superuser connection, only for `flask db upgrade` |
| `DEMO_PASSWORD` | Password of the demo account |
| `OLLAMA_URL` | Ollama address |
| `OLLAMA_MODEL` | Model name in Ollama |
| `APP_ENV` | `production` turns on secure cookies (needs HTTPS) |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USE_TLS`, `MAIL_USERNAME`, `MAIL_PASSWORD`, `MAIL_FROM` | Optional SMTP for password reset mail. Without `MAIL_SERVER` the link is printed to the server console |
| `SCHEDULER_ENABLED` | `1` sends reminders also when no browser is open |

### Scripts

| Command | Action |
|---|---|
| `flask run` | Starts the app for development |
| `flask db upgrade` | Creates or updates the tables |
| `flask seed` | Loads the emotions and the demo data |
| `pytest` | Runs the tests |

### Project structure

```
app/blueprints/   page routes and the JSON API
app/schemas/      request and response shapes
app/services/     logic, PDF reports and email
app/models/       database tables
app/repositories/ database queries
app/ai/           everything related to the model
app/templates/    pages
app/static/       styles, scripts and images
app/i18n/         translations (bg and en)
migrations/       database migrations
tests/            tests
```
