# Собствен сървър · Self-hosting

[Български](#български) · [English](#english)

---

## Български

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

---

## English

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
