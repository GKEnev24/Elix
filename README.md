<div align="center">

<img src="app/static/img/icon.svg" alt="" width="88">

# Elix

**Разбери какво чувстваш и защо. · Understand what you feel and why.**

![Python](https://img.shields.io/badge/Python-3.12+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3-000000?logo=flask&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16+-4169E1?logo=postgresql&logoColor=white)
![Gemma 3](https://img.shields.io/badge/AI-Gemma%203%204B%20·%20local-7c6cf2)
![Tests](https://img.shields.io/badge/tests-574%20passing-2ea44f)
![License](https://img.shields.io/badge/license-GPL--3.0-blue)

[Български](#български) · [English](#english) · [Демо / Live](https://elix-galin.spaincentral.cloudapp.azure.com)

<img src="docs/images/dashboard.png" alt="Elix dashboard" width="860">

</div>

---

## Български

Elix е уеб приложение за емоционална осъзнатост за ученици и млади хора. Отбелязваш настроението си с едно докосване, а Elix ти показва какво се повтаря, с какво е свързано и кои малки стъпки помагат. Изкуственият интелект работи локално – личните записи не напускат сървъра.

> Elix е инструмент за самонаблюдение. Не е психолог и не поставя диагнози.

### Какво има вътре

| | |
|---|---|
| 😊 **Отметка за секунди** | Настроение, до 3 чувства и бележка. „Днес: 3 малки стъпки“ води през деня. |
| 📅 **Календар** | Лице за всеки ден, избор на ден или период, чувствата оцветяват дните. Училищни събития: контролни, изпити, срокове. |
| 🎡 **Карта на настроението** | Колело на емоциите, най-добри и най-трудни дни, връзки с дейности и сън. |
| 🔮 **Прогноза и анализ** | Опиши ситуация – AI показва емоциите, вероятните причини и 2–3 малки стъпки. Наблюденията казват на колко дни се базират. |
| 💬 **Асистент** | Разговор, който пита и изслушва; предлага дишане и отпускане. |
| 🛡️ **План за безопасност** | Личен план за трудни моменти: знаци, какво помага, хора за обаждане. Собствени безопасни и тревожни фрази настройват проверката за криза. |
| 🆘 **Подкрепа при криза** | Тревожни думи → карта със 116 111 и 112 вместо съвети. Проверката е преди модела. |
| 🌐 **Два езика** | Български и английски; и собственият текст се показва на езика на страницата. |
| 🔒 **Поверителност** | AI само със съгласие, изтегляне на всички данни, изтриване, ПИН заключване. |
| 📱 **На телефона** | Инсталира се като приложение (PWA). |

<p align="center">
  <img src="docs/images/mood-calendar.png" alt="Календар" width="49%">
  <img src="docs/images/safety-plan.png" alt="План за безопасност" width="49%">
</p>
<p align="center">
  <img src="docs/images/phone-checkin.png" alt="Отметка на телефон" width="24%">
  <img src="docs/images/phone-dashboard.png" alt="Табло на телефон" width="24%">
  <img src="docs/images/phone-mood-map.png" alt="Карта на телефон" width="24%">
</p>

### Технологии

- **Сървър:** Python 3.12+, Flask, SQLAlchemy 2, Flask-Migrate, pydantic, Flask-Login, Flask-WTF, Flask-Limiter, reportlab, waitress
- **База данни:** PostgreSQL
- **Интерфейс:** Jinja2, HTML, CSS, JavaScript без компилиране, Chart.js, PWA
- **Изкуствен интелект:** Gemma 3 4B, локално с Ollama
- **Хостинг:** Microsoft Azure (Ubuntu VM), Caddy (HTTPS), systemd
- **Тестове:** pytest – 574 теста

### Бърз старт

Нужни са Python 3.12+, PostgreSQL с празна база `elix` и [Ollama](https://ollama.com) с `ollama pull gemma3:4b`.

```bash
git clone https://github.com/GKEnev24/Elix.git && cd Elix
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                              # macOS/Linux: cp; сложи SECRET_KEY и DATABASE_URL
flask db upgrade
flask seed
flask run                                           # http://localhost:5000
```

### Документация

| | |
|---|---|
| [docs/development.md](docs/development.md) | Разработка: PostgreSQL, роли и пароли, `.env`, команди, структура |
| [docs/api.md](docs/api.md) | Всички адреси на JSON API |
| [docs/deploy-azure.md](docs/deploy-azure.md) | Инсталиране на Azure VM, обновяване, AI тунел към компютър с GPU |
| [docs/self-hosting.md](docs/self-hosting.md) | Собствен сървър у дома: HTTPS, рутер, защитна стена, проверка |
| [submission/](submission/README.md) | Материали за конкурса: документация, тестове, ръководства |

### Екип

**Галин Енев** (GKEnev24) и **Мария Павлова** (MKPavlova24) – 10 клас, ПГКПИ, гр. Бургас.
Ръководител: Росица Бъндева.

### Лиценз

[GNU GPL v3](LICENSE). Моделът Gemma не е част от кода; всеки го изтегля сам и важат [Gemma Terms of Use](https://gemma.ai/resources/terms). Лицензи на библиотеките: [submission/licences/THIRD_PARTY.md](submission/licences/THIRD_PARTY.md).

---

## English

Elix is a web app for emotional awareness, made for students and young people. You check in with one tap, and Elix shows what keeps coming back, what it goes together with, and which small steps help. The AI runs locally – private entries never leave the server.

> Elix is a tool for self-observation. It is not a psychologist and does not give a diagnosis.

### What's inside

| | |
|---|---|
| 😊 **Check in within seconds** | Mood, up to 3 feelings and a note. "Today: 3 small steps" guides the day. |
| 📅 **Calendar** | A face for every day, pick a day or a range, feelings highlight the days. School events: tests, exams, deadlines. |
| 🎡 **Mood Map** | Wheel of emotions, best and hardest weekdays, links with activities and sleep. |
| 🔮 **Forecast and analysis** | Describe a situation – the AI shows the emotions, likely triggers and 2–3 small steps. Insights say how many days they are based on. |
| 💬 **Assistant** | A conversation that asks and listens; suggests breathing and relaxation. |
| 🛡️ **Safety plan** | A personal plan for hard moments: warning signs, what helps, people to call. Your own safe and warning phrases tune the crisis check. |
| 🆘 **Crisis support** | Worrying words → a card with 116 111 and 112 instead of tips. The check runs before the model. |
| 🌐 **Two languages** | Bulgarian and English; even your own text is shown in the page language. |
| 🔒 **Privacy** | AI only with consent, export of all data, deletion, PIN lock. |
| 📱 **On the phone** | Installs like an app (PWA). |

### Tech stack

- **Server:** Python 3.12+, Flask, SQLAlchemy 2, Flask-Migrate, pydantic, Flask-Login, Flask-WTF, Flask-Limiter, reportlab, waitress
- **Database:** PostgreSQL
- **Interface:** Jinja2, HTML, CSS, JavaScript with no build step, Chart.js, PWA
- **AI:** Gemma 3 4B, running locally in Ollama
- **Hosting:** Microsoft Azure (Ubuntu VM), Caddy (HTTPS), systemd
- **Tests:** pytest – 574 tests

### Quick start

You need Python 3.12+, PostgreSQL with an empty database `elix`, and [Ollama](https://ollama.com) with `ollama pull gemma3:4b`.

```bash
git clone https://github.com/GKEnev24/Elix.git && cd Elix
python -m venv .venv && .venv\Scripts\activate      # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                              # macOS/Linux: cp; set SECRET_KEY and DATABASE_URL
flask db upgrade
flask seed
flask run                                           # http://localhost:5000
```

### Documentation

| | |
|---|---|
| [docs/development.md](docs/development.md) | Development: PostgreSQL, roles and passwords, `.env`, commands, structure |
| [docs/api.md](docs/api.md) | Every JSON API endpoint |
| [docs/deploy-azure.md](docs/deploy-azure.md) | Installing on an Azure VM, updating, AI tunnel to a GPU computer |
| [docs/self-hosting.md](docs/self-hosting.md) | A home server: HTTPS, router, firewall, checklist |
| [submission/](submission/README.md) | Competition materials: documentation, tests, guides |

### Team

**Galin Enev** (GKEnev24) and **Maria Pavlova** (MKPavlova24) – 10th grade, PGKPI, Burgas.
Supervisor: Rositsa Bandeva.

### Licence

[GNU GPL v3](LICENSE). The Gemma model is not part of the code; each user downloads it and the [Gemma Terms of Use](https://gemma.ai/resources/terms) apply. Library licences: [submission/licences/THIRD_PARTY.md](submission/licences/THIRD_PARTY.md).
