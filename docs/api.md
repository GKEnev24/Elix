# API

[Български](#български) · [English](#english)

---

## Български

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

---

## English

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
