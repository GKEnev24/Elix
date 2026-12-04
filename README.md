# Elix

**Разбери какво чувстваш и защо. · Understand what you feel and why.**

[Български](#български) · [English](#english)

---

## Български

Elix е уеб приложение за емоционална осъзнатост, насочено към ученици и млади хора. Пишеш няколко реда за деня си, а изкуствен интелект показва какви емоции има в тях, какво вероятно ги е предизвикало и какви малки стъпки могат да помогнат.

> Elix е инструмент за самонаблюдение. Не е психолог и не поставя диагнози.

### Проблемът

Много ученици изпитват стрес и напрежение, но не могат да кажат точно защо. Не проследяват настроението си и не забелязват кои събития се повтарят и им влияят най-силно.

### Решението

1. **Отбелязваш настроението си** с едно докосване, а в „Анализ“ можеш да опишеш ситуация на български или английски.
2. **AI анализира текста** и разпознава емоциите и тяхната сила, както и вероятните причини (училище, семейство, приятели, сън и други).
3. **Получаваш кратко отражение и 2–3 малки стъпки**, например дихателно упражнение или разделяне на задача на части.
4. **Календарът и картата на настроението** показват какво се повтаря във времето.

### Функции

| Функция | Какво прави |
|---|---|
| Настроение и календар | Отметка с едно докосване; всеки ден в календара показва настроението, а докосване на ден показва отметките му |
| Анализ | Пишеш ситуация и AI показва емоциите, причините и малки стъпки (текстът не се запазва) |
| План за безопасност | Личен план за трудни моменти с телефони за помощ |
| Карта на настроението | Най-чести емоции, най-добри и най-трудни дни от седмицата, връзка между причини и настроение, седмична тенденция, календар |
| Седмично обобщение | Кратък текст от AI за последните 7 дни |
| Дихателно упражнение | Анимирано водено дишане за около минута |
| Подкрепа при криза | При тревожен запис вместо съвети се показва карта с телефони за помощ (116 111 и 112) |
| Профил | Можеш да пишеш като гост или да си направиш профил с имейл и парола |
| Два езика | Целият интерфейс е на български и английски |
| Демо данни | Бутон на началната страница зарежда около шест седмици примерни записи |

### Технологии

| Област | Технология |
|---|---|
| Език | Python 3.12 или по-нова версия |
| Framework | Flask (app factory и blueprints) |
| Шаблони и интерфейс | Jinja2, HTML, CSS и JavaScript без стъпка за компилиране |
| Графики | Chart.js |
| База данни | PostgreSQL със SQLAlchemy 2 и Flask-Migrate |
| Вход и защита | Flask-Login, Flask-WTF (CSRF), Flask-Limiter |
| Валидация | pydantic |
| Изкуствен интелект | Gemma 3 4B, стартиран локално с Ollama |
| PDF отчети | reportlab |
| Тестове | pytest |

Анализът се прави изцяло на твоя компютър. Записите не се изпращат към външни услуги.

### Стартиране

Нужни са [Python](https://www.python.org) 3.12 или по-нова версия, [PostgreSQL](https://www.postgresql.org) с празна база данни `elix` и [Ollama](https://ollama.com) с изтеглен модел Gemma 3 4B (`ollama pull gemma3:4b`).

```bash
git clone <адрес на хранилището>
cd <папка на проекта>
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
flask db upgrade
flask seed
flask run
```

След това отвори http://localhost:5000.

- В `.env` смени `SECRET_KEY` и сложи паролата си за PostgreSQL в `DATABASE_URL`.
- `flask seed` зарежда списъка с емоции и демо потребител с около шест седмици записи.
- На macOS и Linux използвай `source .venv/bin/activate` и `cp` вместо `copy`.
- За HTTPS при разработка стартирай с `flask run --cert=adhoc`.
- Ollama трябва да работи на `http://localhost:11434`. Името на модела се задава в `.env` чрез `OLLAMA_MODEL` и трябва да съвпада с име от `ollama list`.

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

### API

Всички адреси са под `/api`, приемат и връщат JSON и изискват вход (освен регистрация, вход и нова парола). Заявките, които променят данни, изпращат CSRF токена в заглавката `X-CSRFToken`. Грешките изглеждат така: `{"error": "код", "message": "текст на езика на страницата"}`. Датите са в UTC (ISO 8601). Точната форма на всяка заявка и отговор е в `app/schemas/`.

| Област | Адреси |
|---|---|
| Вход | `POST /api/auth/register`, `/login`, `/logout`, `/forgot-password`, `/reset-password`, `GET /api/auth/me` |
| Профил | `GET/PATCH /api/account/profile`, `POST /api/account/change-password`, `DELETE /api/account` |
| Поверителност | `GET/PATCH /api/privacy`, `GET /api/privacy/export`, `DELETE /api/privacy/data` |
| Табло | `GET /api/dashboard` |
| Настроение | `GET/POST /api/moods`, `GET/PATCH/DELETE /api/moods/<id>`, `GET /api/moods/calendar?month=YYYY-MM`, `GET/POST /api/emotions`, `DELETE /api/emotions/<id>` |
| План за безопасност | `GET/PUT /api/safety-plan` |
| AI | `POST /api/ai/analyze`, `POST /api/ai/translate`, `GET /api/ai/compare`, `GET /api/ai/summary`, `GET /api/ai/recommendations`, `POST /api/ai/chat`, `GET/DELETE /api/ai/conversations/<id>`, `GET/POST /api/goals`, `PATCH/DELETE /api/goals/<id>` |
| Дейности | `GET/PUT /api/activities?date=YYYY-MM-DD`, `GET /api/activities/range` |
| Статистика | `GET /api/stats/overview`, `/distribution`, `/trend`, `/compare-weeks`, `/correlations`, `GET /api/reports/progress.pdf` |
| Карта на настроението | `GET /api/moodmap?period=week|month`, `GET /api/moodmap/emotion/<key>` |
| Известия | `GET/PATCH /api/notifications/settings`, `GET /api/notifications`, `GET /api/notifications/due`, `POST /api/notifications/<id>/read` |

### Достъп от други устройства и от интернет

Elix пази лични записи за емоции, затова го отваряй навън само по описания тук начин.

**1. Сървър за production.** `flask run` е само за разработка. За достъп от други устройства:

```bash
python serve.py
```

В `.env` сложи `APP_ENV=production` и дълъг случаен `SECRET_KEY` (иначе сървърът отказва да стартира):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

**2. HTTPS (препоръчително).** При обикновено пренасочване на порт в рутера връзката е HTTP: паролите минават некриптирани и защитените бисквитки не работят. Сложи пред Elix една от двете възможности:

- **Cloudflare Tunnel** (без пренасочване на портове в рутера): `cloudflared tunnel --url http://127.0.0.1:5000` или постоянен тунел към твой домейн.
- **Caddy** с домейн (или безплатно име от DuckDNS). Файл `Caddyfile`:

  ```
  elix.example.com {
      reverse_proxy 127.0.0.1:5000
  }
  ```

  Caddy сам взема и подновява HTTPS сертификат. В рутера пренасочи портове 80 и 443 към компютъра с Caddy.

И в двата случая в `.env`: `HOST=127.0.0.1`, `TRUSTED_PROXIES=1`, `PUBLIC_URL=https://твоят-домейн`, `ALLOWED_HOSTS=твоят-домейн`.

**3. Какво се пренасочва в рутера.** САМО портът на уеб сървъра (443 и 80 за Caddy, или нищо при Cloudflare Tunnel). Никога 5432 (PostgreSQL) и никога 11434 (Ollama).

**Стъпки в рутера (общо):** отвори администрацията на рутера (обикновено `http://192.168.0.1` или `http://192.168.1.1`), намери „Port Forwarding“ / „Virtual Server“, добави правило от външен порт 443 към вътрешния IP адрес на компютъра, порт 443 (и същото за 80).

**Вътрешният IP адрес** на компютъра: `ipconfig` в Command Prompt, редът „IPv4 Address“ (например `192.168.1.23`). Задай му постоянен адрес в рутера (DHCP reservation), за да не се сменя.

**Защитна стена на Windows.** Правилото трябва да го добавиш ти, като администратор. В PowerShell, пуснат като администратор:

```bash
New-NetFirewallRule -DisplayName "Elix HTTPS" -Direction Inbound -Protocol TCP -LocalPort 443 -Action Allow -Profile Private
```

Само в домашната мрежа, без Caddy: порт 5000 и `-Profile Private`.

**Само в домашната мрежа, без HTTPS.** `ELIX_ALLOW_INSECURE_COOKIES=1` и `HOST=0.0.0.0`. Това изключва защитата на бисквитките и при стартиране се показва предупреждение. Никога не го използвай заедно с пренасочване на порт към интернет.

**Проверка преди отваряне навън:**

- [ ] `APP_ENV=production` и нов дълъг `SECRET_KEY`
- [ ] HTTPS през Caddy или Cloudflare Tunnel, `ELIX_ALLOW_INSECURE_COOKIES` не е включено
- [ ] `HOST=127.0.0.1`, `TRUSTED_PROXIES=1`, `PUBLIC_URL` и `ALLOWED_HOSTS` са попълнени
- [ ] в рутера са пренасочени само 80/443, а не 5000, 5432 или 11434
- [ ] PostgreSQL има силна парола и слуша само на `localhost`
- [ ] демо профилът е изключен (`ELIX_ENABLE_DEMO` не е зададено). На публичен сървър пусни само `flask seed`: в production той добавя само списъка с емоции. Демо профил само с `flask seed --with-demo` заедно с `ELIX_ENABLE_DEMO=1`
- [ ] има скорошно резервно копие (`pg_dump`)

Входът е ограничен до 5 опита в минута и имейлът се заключва за 15 минути след 5 грешни пароли. AI заявките са ограничени на потребител, а моделът обработва малко заявки наведнъж, за да не блокира компютъра.

### Поверителност и сигурност

- Записите се изпращат към модела само след изрично съгласие (`ai_consent`), иначе AI адресите връщат `403`.
- Всеки потребител вижда само своите данни. Паролите се пазят само като хеш, връзките за нова парола важат един час и само веднъж.
- Входът е ограничен до 5 опита в минута. Бисквитките са `HttpOnly` и `SameSite=Lax`, а с `APP_ENV=production` и `Secure`.
- От настройките може да се изтегли всичко (JSON), да се изтрият всички записи или целият профил.
- Резервно копие на базата: `pg_dump -U postgres -Fc elix > elix.dump`, възстановяване: `pg_restore -U postgres -d elix elix.dump`.
- Напомнянията работят, докато сайтът е отворен. За напомняния и без отворен браузър сложи `SCHEDULER_ENABLED=1` в `.env`.

### Лиценз

Elix е свободен софтуер под лиценза GNU General Public License, версия 3 (GPL-3.0); пълният текст е във файла [LICENSE](LICENSE). Авторите предоставят на държавата и на всеки потребител правото свободно да използва, изучава, променя и разпространява програмата при условията на този лиценз. Програмата се предоставя без каквато и да е гаранция.

Gemma is provided under and subject to the Gemma Terms of Use found at gemma.ai/resources/terms. AI моделът не е част от изходния код на Elix и всеки потребител го изтегля сам с `ollama pull`. Лицензите на използваните библиотеки са описани в [submission/licences/THIRD_PARTY.md](submission/licences/THIRD_PARTY.md).

### Екип

- GKEnev24
- MKPavlova24

---

## English

Elix is a web app for emotional awareness, made for students and young people. You write a few lines about your day, and AI points out the emotions in them, what may have set them off, and a couple of small steps that can help.

> Elix is a tool for self-observation. It is not a psychologist and does not give a diagnosis.

### The problem

Many students feel stressed or tense but cannot say exactly why. They do not track their mood and do not notice which events keep coming back and affect them the most.

### The solution

1. **You check in** with one tap, and on Analysis you can describe a situation in Bulgarian or English.
2. **AI analyses the text** and recognises the emotions and their intensity, along with the likely triggers (school, family, friends, sleep and others).
3. **You get a short reflection and 2–3 small steps**, such as a breathing exercise or splitting a task into parts.
4. **The calendar and the Mood Map** show what repeats over time.

### Features

| Feature | What it does |
|---|---|
| Mood and calendar | A one-tap check-in; every day on the calendar shows the mood, and tapping a day shows its check-ins |
| Analysis | Describe a situation and the AI shows the emotions, triggers and small steps (the text is not saved) |
| Safety plan | A personal plan for hard moments, with help lines |
| Mood Map | Most frequent emotions, best and hardest weekdays, triggers linked to mood, weekly trend, calendar |
| Weekly summary | A short AI text about the last 7 days |
| Breathing exercise | Animated guided breathing for about a minute |
| Crisis support | A worrying entry shows a card with help lines (116 111 and 112) instead of tips |
| Account | Write as a guest or create an account with email and password |
| Two languages | The whole interface is in Bulgarian and English |
| Demo data | A button on the home page loads about six weeks of sample entries |

### Tech stack

| Area | Technology |
|---|---|
| Language | Python 3.12 or newer |
| Framework | Flask (app factory and blueprints) |
| Templates and interface | Jinja2, HTML, CSS and JavaScript with no build step |
| Charts | Chart.js |
| Database | PostgreSQL with SQLAlchemy 2 and Flask-Migrate |
| Sign-in and protection | Flask-Login, Flask-WTF (CSRF), Flask-Limiter |
| Validation | pydantic |
| AI | Gemma 3 4B, running locally in Ollama |
| PDF reports | reportlab |
| Tests | pytest |

The analysis runs entirely on your computer. Entries are not sent to outside services.

### Getting started

You need [Python](https://www.python.org) 3.12 or newer, [PostgreSQL](https://www.postgresql.org) with an empty database named `elix`, and [Ollama](https://ollama.com) with the Gemma 3 4B model pulled (`ollama pull gemma3:4b`).

```bash
git clone <repository url>
cd <project folder>
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
flask db upgrade
flask seed
flask run
```

Then open http://localhost:5000.

- In `.env` change `SECRET_KEY` and put your PostgreSQL password into `DATABASE_URL`.
- `flask seed` loads the emotion list and a demo user with about six weeks of entries.
- On macOS and Linux use `source .venv/bin/activate` and `cp` instead of `copy`.
- For HTTPS in development start with `flask run --cert=adhoc`.
- Ollama must be running on `http://localhost:11434`. The model name is set in `.env` with `OLLAMA_MODEL` and must match a name from `ollama list`.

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

### API

Everything is under `/api`, takes and returns JSON and needs a signed-in user (except sign-up, sign-in and password reset). Requests that change data send the CSRF token in the `X-CSRFToken` header. Errors look like `{"error": "code", "message": "text in the page language"}`. Dates are UTC (ISO 8601). The exact shape of every request and response is in `app/schemas/`.

| Area | Endpoints |
|---|---|
| Sign-in | `POST /api/auth/register`, `/login`, `/logout`, `/forgot-password`, `/reset-password`, `GET /api/auth/me` |
| Profile | `GET/PATCH /api/account/profile`, `POST /api/account/change-password`, `DELETE /api/account` |
| Privacy | `GET/PATCH /api/privacy`, `GET /api/privacy/export`, `DELETE /api/privacy/data` |
| Dashboard | `GET /api/dashboard` |
| Mood | `GET/POST /api/moods`, `GET/PATCH/DELETE /api/moods/<id>`, `GET /api/moods/calendar?month=YYYY-MM`, `GET/POST /api/emotions`, `DELETE /api/emotions/<id>` |
| Safety plan | `GET/PUT /api/safety-plan` |
| AI | `POST /api/ai/analyze`, `POST /api/ai/translate`, `GET /api/ai/compare`, `GET /api/ai/summary`, `GET /api/ai/recommendations`, `POST /api/ai/chat`, `GET/DELETE /api/ai/conversations/<id>`, `GET/POST /api/goals`, `PATCH/DELETE /api/goals/<id>` |
| Activities | `GET/PUT /api/activities?date=YYYY-MM-DD`, `GET /api/activities/range` |
| Statistics | `GET /api/stats/overview`, `/distribution`, `/trend`, `/compare-weeks`, `/correlations`, `GET /api/reports/progress.pdf` |
| Mood Map | `GET /api/moodmap?period=week|month`, `GET /api/moodmap/emotion/<key>` |
| Notifications | `GET/PATCH /api/notifications/settings`, `GET /api/notifications`, `GET /api/notifications/due`, `POST /api/notifications/<id>/read` |

### Access from other devices and the internet

Elix stores private emotional records, so open it to others only the way described here.

**1. Production server.** `flask run` is for development only. For access from other devices:

```bash
python serve.py
```

In `.env` set `APP_ENV=production` and a long random `SECRET_KEY` (otherwise the server refuses to start):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

**2. HTTPS (recommended).** A plain router port-forward is HTTP: passwords travel unencrypted and secure cookies do not work. Put one of these in front of Elix:

- **Cloudflare Tunnel** (no router port-forward needed): `cloudflared tunnel --url http://127.0.0.1:5000`, or a named tunnel to your own domain.
- **Caddy** with a domain (or a free DuckDNS name). A `Caddyfile`:

  ```
  elix.example.com {
      reverse_proxy 127.0.0.1:5000
  }
  ```

  Caddy gets and renews the HTTPS certificate by itself. In the router forward ports 80 and 443 to the computer running Caddy.

Either way, in `.env`: `HOST=127.0.0.1`, `TRUSTED_PROXIES=1`, `PUBLIC_URL=https://your-domain`, `ALLOWED_HOSTS=your-domain`.

**3. What to forward in the router.** ONLY the web port (443 and 80 for Caddy, or nothing with Cloudflare Tunnel). Never 5432 (PostgreSQL) and never 11434 (Ollama).

**Router steps (in general):** open the router's admin page (often `http://192.168.0.1` or `http://192.168.1.1`), find "Port Forwarding" / "Virtual Server", add a rule from external port 443 to the computer's LAN IP address, port 443 (and the same for 80).

**The computer's LAN IP:** run `ipconfig` in Command Prompt and read "IPv4 Address" (for example `192.168.1.23`). Give it a fixed address in the router (DHCP reservation) so it does not change.

**Windows Firewall.** You add the rule yourself, as an administrator. In PowerShell run as administrator:

```bash
New-NetFirewallRule -DisplayName "Elix HTTPS" -Direction Inbound -Protocol TCP -LocalPort 443 -Action Allow -Profile Private
```

Home network only, without Caddy: port 5000 and `-Profile Private`.

**Home network only, without HTTPS.** `ELIX_ALLOW_INSECURE_COOKIES=1` and `HOST=0.0.0.0`. This turns off the cookie protection and logs a warning at start-up. Never use it together with a port-forward to the internet.

**Checklist before opening it up:**

- [ ] `APP_ENV=production` and a new long `SECRET_KEY`
- [ ] HTTPS through Caddy or Cloudflare Tunnel, `ELIX_ALLOW_INSECURE_COOKIES` not set
- [ ] `HOST=127.0.0.1`, `TRUSTED_PROXIES=1`, `PUBLIC_URL` and `ALLOWED_HOSTS` filled in
- [ ] the router forwards only 80/443, never 5000, 5432 or 11434
- [ ] PostgreSQL has a strong password and listens on `localhost` only
- [ ] the demo account is off (`ELIX_ENABLE_DEMO` not set). On a public server run plain `flask seed`: in production it adds only the emotion list. A demo account only with `flask seed --with-demo` together with `ELIX_ENABLE_DEMO=1`
- [ ] there is a recent backup (`pg_dump`)

Sign-in is limited to 5 attempts a minute and an email is locked for 15 minutes after 5 wrong passwords. AI requests are limited per user, and the model handles only a few requests at a time so the computer does not freeze.

### Privacy and security

- Entries go to the model only after explicit consent (`ai_consent`); otherwise the AI endpoints answer `403`.
- Every user sees only their own data. Passwords are stored only as a hash; password reset links work once and for one hour.
- Sign-in is limited to 5 attempts a minute. Cookies are `HttpOnly` and `SameSite=Lax`, and also `Secure` with `APP_ENV=production`.
- From the settings you can download everything (JSON), delete all entries, or delete the whole account.
- Database backup: `pg_dump -U postgres -Fc elix > elix.dump`, restore: `pg_restore -U postgres -d elix elix.dump`.
- Reminders work while the site is open. For reminders without an open browser set `SCHEDULER_ENABLED=1` in `.env`.

### Licence

Elix is free software under the GNU General Public License, version 3 (GPL-3.0); the full text is in [LICENSE](LICENSE). The authors grant the state and every user the right to use, study, change and share the program freely under the terms of that licence. The program comes with no warranty of any kind.

Gemma is provided under and subject to the Gemma Terms of Use found at gemma.ai/resources/terms. The AI model is not part of the Elix source code; each user downloads it with `ollama pull`. The licences of the libraries it uses are listed in [submission/licences/THIRD_PARTY.md](submission/licences/THIRD_PARTY.md).

### Team

- GKEnev24
- MKPavlova24
