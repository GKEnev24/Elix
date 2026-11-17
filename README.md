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

1. **Пишеш запис** в дневника на български или английски.
2. **AI анализира текста** и разпознава емоциите и тяхната сила, както и вероятните причини (училище, семейство, приятели, сън и други).
3. **Получаваш кратко отражение и 2–3 малки стъпки**, например дихателно упражнение или разделяне на задача на части.
4. **Картата на настроението** събира записите и показва какво се повтаря във времето.

### Функции

| Функция | Какво прави |
|---|---|
| Дневник | Запис на деня и карта с анализ на емоциите |
| История | Списък с всички записи, преглед и изтриване |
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

### Настройки (`.env`)

| Променлива | Значение |
|---|---|
| `SECRET_KEY` | Таен ключ за сесиите, дълъг случаен низ |
| `DATABASE_URL` | Връзка към PostgreSQL |
| `OLLAMA_URL` | Адрес на Ollama |
| `OLLAMA_MODEL` | Име на модела в Ollama |
| `APP_ENV` | `production` включва защитените бисквитки (нужен е HTTPS) |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD` | По желание. Без тях връзката за нова парола се изписва в конзолата на сървъра |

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

1. **You write an entry** in the journal, in Bulgarian or English.
2. **AI analyses the text** and recognises the emotions and their intensity, along with the likely triggers (school, family, friends, sleep and others).
3. **You get a short reflection and 2–3 small steps**, such as a breathing exercise or splitting a task into parts.
4. **The Mood Map** gathers the entries and shows what repeats over time.

### Features

| Feature | What it does |
|---|---|
| Journal | An entry about your day and a card with the emotion analysis |
| History | A list of all entries, with view and delete |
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

### Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `SECRET_KEY` | Secret key for the sessions, a long random string |
| `DATABASE_URL` | PostgreSQL connection |
| `OLLAMA_URL` | Ollama address |
| `OLLAMA_MODEL` | Model name in Ollama |
| `APP_ENV` | `production` turns on secure cookies (needs HTTPS) |
| `MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD` | Optional. Without them the password reset link is printed to the server console |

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

### Team

- GKEnev24
- MKPavlova24
