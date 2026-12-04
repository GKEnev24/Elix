# Пускане на Elix за журито / Running Elix for the jury

Има два начина. Екипът избира един от тях; и двата използват вече готовите настройки за production (`python serve.py`, HTTPS чрез Caddy или Cloudflare Tunnel, ограничения на опитите, защитени бисквитки). Подробности за всяка настройка има в основния `README.md`, раздел „Достъп от други устройства и от интернет“.

There are two ways. The team picks one; both use the production settings that are already built (`python serve.py`, HTTPS through Caddy or Cloudflare Tunnel, attempt limits, secure cookies). Every setting is explained in the main `README.md`, section "Access from other devices and the internet".

---

## Вариант А: демонстрация от лаптопа на екипа / Option A: demo from the team's laptop

Подходящ, когато журито гледа на живо или получава връзка за кратко време. Моделът работи на лаптопа, затова лаптопът трябва да е включен и свързан през цялото време.

Best when the jury watches live or gets a link for a short time. The model runs on the laptop, so the laptop must stay on and online the whole time.

### 1. Еднократна подготовка / One-time setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
flask db upgrade
flask seed --jury
ollama pull gemma3:4b
```

В `.env` попълнете / In `.env` fill in:

```
APP_ENV=production
SECRET_KEY=<дълъг случаен низ: python -c "import secrets; print(secrets.token_urlsafe(48))">
DATABASE_URL=postgresql+psycopg://elix_app:<парола>@localhost:5432/elix
HOST=127.0.0.1
TRUSTED_PROXIES=1
# по време на оценяването – моделът остава зареден и отговаря без 20 секунди чакане
ELIX_AI_WARMUP=1
ELIX_AI_KEEP_ALIVE=30m
```

`flask seed --jury` създава три тестови профила и записва паролите им във файл, който не се качва в git (вижте `JURY_ACCOUNTS.md`).

### 2. В деня на демонстрацията / On the day

1. Пуснете PostgreSQL (със скрипта за стартиране, който използвате на този компютър).
2. Пуснете Ollama: `ollama serve` (или приложението Ollama).
3. Пуснете Elix: `.venv\Scripts\python.exe serve.py`
4. Отворете връзка навън – изберете едно:
   - **Cloudflare Tunnel (без настройки в рутера):** `cloudflared tunnel --url http://127.0.0.1:5000`. Програмата показва адрес `https://….trycloudflare.com`. Сложете го в `.env` като `PUBLIC_URL=` и името без `https://` като `ALLOWED_HOSTS=`, после рестартирайте `serve.py`.
   - **Caddy с домейн или DuckDNS:** пренасочете портове 80 и 443 в рутера към лаптопа и пуснете Caddy с `Caddyfile` от README. Никога не пренасочвайте 5000, 5432 (PostgreSQL) или 11434 (Ollama).
5. Влезте сами с един от профилите на журито от телефона, през външния адрес, за да проверите всичко.

### 3. Какво да кажете на журито / What to tell the jury

- Адресът (`https://…`) и данните за вход от `JURY_ACCOUNTS.md` (изпратете паролите отделно от адреса).
- „AI анализът работи изцяло на нашия компютър с модела Gemma 3 4B; нищо не се изпраща към външни услуги. Първият анализ може да отнеме до 20 секунди, следващите – около 5.“
- „За да видите AI функциите, разрешете AI анализа в Настройки → Поверителност (той е изключен по подразбиране, защото данните са лични).“
- „Elix е инструмент за самонаблюдение, не психолог; при тревожен запис показва телефони за помощ (116 111, 112).“
- В какви часове лаптопът ще е включен.

---

## Вариант Б: на сървър в интернет / Option B: hosted online

Подходящ, когато журито трябва да има достъп по всяко време. Нужен е компютър, който може да пусне модела:

| Сървър / Server | Модел / Model | Отговор / Answer time |
|---|---|---|
| с видеокарта (GPU, поне 6 GB VRAM) | `gemma3:4b` (както в разработката) | 3–6 s |
| само процесор, 8+ GB RAM | `gemma3:4b` | 20–60 s на отговор |
| само процесор, по-малко памет | по-малък модел, напр. `gemma3:1b` (`OLLAMA_MODEL=gemma3:1b`) | по-бързо, но по-слаби анализи |

Elix работи и без модела: настроение, план за безопасност, статистика, карта, експерименти и подсказки с готови текстове. Само AI анализът и чатът показват „не е достъпно в момента“.

### Стъпки / Steps

1. Linux сървър (например Ubuntu 24.04) с Python 3.12+, PostgreSQL 16+ и Ollama.
2. `git clone https://github.com/GKEnev24/Elix.git` и стъпките от вариант А, точка 1.
3. Създайте ролята на приложението: `psql -h localhost -U postgres -d elix -v app_password='…' -f migrations/sql/app_role.sql`.
4. В `.env`: `APP_ENV=production`, нов `SECRET_KEY`, `HOST=127.0.0.1`, `TRUSTED_PROXIES=1`, `PUBLIC_URL=https://<домейн>`, `ALLOWED_HOSTS=<домейн>`, `SCHEDULER_ENABLED=1`.
5. Caddy пред приложението (автоматичен HTTPS):

   ```
   elix.example.com {
       reverse_proxy 127.0.0.1:5000
   }
   ```

6. Пуснете `python serve.py` като услуга (systemd), за да тръгва сам след рестарт.
7. Защитна стена: отворени само 80 и 443. PostgreSQL и Ollama слушат само на `localhost`.
8. Резервно копие преди оценяването: `pg_dump -U postgres -Fc elix > elix.dump`.

---

## Проверка преди оценяването / Before judging

- [ ] PostgreSQL работи (`flask db check` не показва грешки).
- [ ] Ollama работи и моделът е изтеглен (`ollama list` показва `gemma3:4b` или избрания модел).
- [ ] Видеопаметта (VRAM) е свободна: затворени са игри, видеоредактори и други модели.
- [ ] Elix е пуснат със `serve.py` и `APP_ENV=production`; при старт няма грешка за `SECRET_KEY`.
- [ ] HTTPS работи: адресът започва с `https://` и браузърът не показва предупреждение.
- [ ] `PUBLIC_URL` и `ALLOWED_HOSTS` съвпадат с адреса, който получава журито.
- [ ] Всеки профил на журито влиза успешно от друго устройство през външния адрес.
- [ ] Един текст в „Анализ“ с разрешен AI анализ показва карта с емоции (и моделът е зареден).
- [ ] В рутера са пренасочени само 80/443 (или нищо при Cloudflare Tunnel) – никога 5000, 5432, 11434.
- [ ] Има свежо резервно копие на базата (`pg_dump`).
- [ ] Демо профилът е изключен (`ELIX_ENABLE_DEMO` не е зададено), освен ако не е нарочно включен.
