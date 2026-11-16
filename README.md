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
| Език | TypeScript |
| Framework | Next.js 16 (App Router), React 19 |
| Стилове | Tailwind CSS 4 |
| Преводи | next-intl |
| Графики | Recharts |
| База данни | SQLite с Prisma 7 |
| Валидация | Zod |
| Изкуствен интелект | Qwen, стартиран локално с Ollama |

Анализът се прави изцяло на твоя компютър. Записите не се изпращат към външни услуги.

### Стартиране

Нужни са [Node.js](https://nodejs.org) 20 или по-нова версия и [Ollama](https://ollama.com) с изтеглен модел Qwen.

```bash
git clone <адрес на хранилището>
cd <папка на проекта>
copy .env.example .env
npm install
npx prisma migrate dev
npm run seed
npm run dev
```

След това отвори http://localhost:3000.

- `npm run seed` не е задължителна стъпка. Тя добавя демо записите.
- На macOS и Linux използвай `cp` вместо `copy`.
- Ollama трябва да работи на `http://localhost:11434`. Името на модела се задава в `.env` чрез `OLLAMA_MODEL` и трябва да съвпада с име от `ollama list`.

### Настройки (`.env`)

| Променлива | Значение |
|---|---|
| `DATABASE_URL` | Път до базата данни |
| `OLLAMA_URL` | Адрес на Ollama |
| `OLLAMA_MODEL` | Име на модела в Ollama |

### Команди

| Команда | Действие |
|---|---|
| `npm run dev` | Стартира приложението за разработка |
| `npm run build` | Прави продукционна версия |
| `npm run start` | Стартира продукционната версия |
| `npm run seed` | Зарежда демо данните |
| `npm run lint` | Проверка на кода |
| `npm run typecheck` | Проверка на типовете |

### Структура

```
prisma/          схема на базата, миграции и демо данни
messages/        преводи (bg и en), по един файл за всяка част
src/app/         страници и API маршрути
src/components/  компоненти на интерфейса
src/lib/         база данни, статистика, потребители и AI логика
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
| Language | TypeScript |
| Framework | Next.js 16 (App Router), React 19 |
| Styling | Tailwind CSS 4 |
| Translations | next-intl |
| Charts | Recharts |
| Database | SQLite with Prisma 7 |
| Validation | Zod |
| AI | Qwen, running locally in Ollama |

The analysis runs entirely on your computer. Entries are not sent to outside services.

### Getting started

You need [Node.js](https://nodejs.org) 20 or newer and [Ollama](https://ollama.com) with a Qwen model pulled.

```bash
git clone <repository url>
cd <project folder>
copy .env.example .env
npm install
npx prisma migrate dev
npm run seed
npm run dev
```

Then open http://localhost:3000.

- `npm run seed` is optional. It adds the demo entries.
- On macOS and Linux use `cp` instead of `copy`.
- Ollama must be running on `http://localhost:11434`. The model name is set in `.env` with `OLLAMA_MODEL` and must match a name from `ollama list`.

### Configuration (`.env`)

| Variable | Meaning |
|---|---|
| `DATABASE_URL` | Path to the database |
| `OLLAMA_URL` | Ollama address |
| `OLLAMA_MODEL` | Model name in Ollama |

### Scripts

| Command | Action |
|---|---|
| `npm run dev` | Starts the app for development |
| `npm run build` | Builds the production version |
| `npm run start` | Starts the production version |
| `npm run seed` | Loads the demo data |
| `npm run lint` | Lints the code |
| `npm run typecheck` | Checks the types |

### Project structure

```
prisma/          database schema, migrations and demo data
messages/        translations (bg and en), one file per area
src/app/         pages and API routes
src/components/  interface components
src/lib/         database, stats, users and AI logic
```

### Team

- GKEnev24
- MKPavlova24
