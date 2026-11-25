#!/usr/bin/env bash
# Installs Elix on a fresh Ubuntu 24.04 server (no Docker).
#
#   sudo git clone <repo url> /opt/elix
#   cd /opt/elix
#   sudo bash deploy/setup.sh elix-galin.spaincentral.cloudapp.azure.com
#
# Safe to run again: an existing .env (and so the passwords in it) is kept.
set -euo pipefail

DOMAIN="${1:-elix-galin.spaincentral.cloudapp.azure.com}"
APP_DIR=/opt/elix
APP_USER=elix
MODEL=gemma3:4b

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }
[ -f "$APP_DIR/serve.py" ] || { echo "Clone the repository to $APP_DIR first."; exit 1; }
cd "$APP_DIR"

echo "==> 1/8 Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -y
apt-get install -y python3 python3-venv python3-dev git curl zstd postgresql \
    debian-keyring debian-archive-keyring apt-transport-https gpg openssl
if ! command -v caddy >/dev/null; then
    curl -fsSL https://dl.cloudsmith.io/public/caddy/stable/gpg.key \
        | gpg --dearmor -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -fsSL https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt \
        > /etc/apt/sources.list.d/caddy-stable.list
    apt-get update -y
    apt-get install -y caddy
fi

echo "==> 2/8 Service user and settings (.env)"
id "$APP_USER" >/dev/null 2>&1 || useradd --system --home "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
if [ ! -f .env ]; then
    SECRET="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
    PG_SUPER="$(openssl rand -hex 16)"
    PG_APP="$(openssl rand -hex 16)"
    DEMO_PW="$(openssl rand -hex 6)"
    cat > .env <<ENV
SECRET_KEY=$SECRET
DATABASE_URL=postgresql+psycopg://elix_app:$PG_APP@localhost:5432/elix
MIGRATION_DATABASE_URL=postgresql+psycopg://postgres:$PG_SUPER@localhost:5432/elix
DEMO_PASSWORD=$DEMO_PW
OLLAMA_URL=http://localhost:11434
OLLAMA_MODEL=$MODEL
APP_ENV=production
HOST=127.0.0.1
PORT=5000
TRUSTED_PROXIES=1
PUBLIC_URL=https://$DOMAIN
ALLOWED_HOSTS=$DOMAIN
ELIX_ENABLE_DEMO=1
ELIX_AI_WARMUP=1
ELIX_AI_KEEP_ALIVE=24h
ELIX_AI_TIMEOUT=240
AI_MAX_CONCURRENT=1
SCHEDULER_ENABLED=1
ENV
    NEW_ENV=1
else
    NEW_ENV=0
    echo "    .env exists, keeping it"
fi
chown -R "$APP_USER":"$APP_USER" "$APP_DIR"
chmod 600 .env
env_get() { grep -E "^$1=" .env | head -1 | cut -d= -f2-; }
PG_SUPER="$(env_get MIGRATION_DATABASE_URL | sed -E 's#^[^:]+://postgres:([^@]+)@.*#\1#')"
PG_APP="$(env_get DATABASE_URL | sed -E 's#^[^:]+://elix_app:([^@]+)@.*#\1#')"

echo "==> 3/8 PostgreSQL database"
systemctl enable --now postgresql
sudo -u postgres psql -v ON_ERROR_STOP=1 -c "ALTER USER postgres PASSWORD '$PG_SUPER';"
sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='elix'" | grep -q 1 \
    || sudo -u postgres createdb -E UTF8 elix

echo "==> 4/8 Python environment"
sudo -u "$APP_USER" python3 -m venv .venv
sudo -u "$APP_USER" .venv/bin/pip install --upgrade pip
sudo -u "$APP_USER" .venv/bin/pip install -r requirements.txt

echo "==> 5/8 Tables, restricted database role, demo data"
FLASK="sudo -u $APP_USER $APP_DIR/.venv/bin/flask --app run"
$FLASK db upgrade
sudo -u postgres psql -d elix -v ON_ERROR_STOP=1 -v app_password="$PG_APP" -f - < migrations/sql/app_role.sql
$FLASK seed --with-demo

echo "==> 6/8 Ollama and the $MODEL model"
command -v ollama >/dev/null || curl -fsSL https://ollama.com/install.sh | sh
mkdir -p /etc/systemd/system/ollama.service.d
printf '[Service]\nEnvironment="OLLAMA_KEEP_ALIVE=-1"\n' > /etc/systemd/system/ollama.service.d/keepalive.conf
systemctl daemon-reload
systemctl enable --now ollama
for _ in $(seq 1 30); do curl -fs http://localhost:11434/api/tags >/dev/null && break; sleep 2; done
ollama pull "$MODEL"

echo "==> 7/8 Elix service"
install -m 644 deploy/elix.service /etc/systemd/system/elix.service
systemctl daemon-reload
systemctl enable elix
systemctl restart elix

echo "==> 8/8 HTTPS (Caddy)"
sed "s/__DOMAIN__/$DOMAIN/g" deploy/Caddyfile > /etc/caddy/Caddyfile
systemctl enable caddy
systemctl restart caddy

sleep 3
echo
echo "Done. Checks:"
systemctl is-active postgresql ollama elix caddy
curl -fsS -o /dev/null -w "local app: HTTP %{http_code}\n" http://127.0.0.1:5000/ || true
echo
echo "Open: https://$DOMAIN"
if [ "$NEW_ENV" = 1 ]; then
    echo "Demo login: demo@elix.local / $(env_get DEMO_PASSWORD)"
    echo "(the passwords are stored in $APP_DIR/.env, readable only by root and the service user)"
fi
