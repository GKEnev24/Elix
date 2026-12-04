#!/usr/bin/env bash
# Choose where Elix gets its AI answers. Run on the server:
#   sudo bash deploy/model-source.sh tunnel   # the PC with the GPU, through deploy/tunnel.ps1
#   sudo bash deploy/model-source.sh local    # Ollama on this server (CPU, slow)
set -euo pipefail
ENV_FILE=/opt/elix/.env
[ "$(id -u)" -eq 0 ] || { echo "Run with sudo."; exit 1; }

set_env() {  # set_env KEY VALUE: replace the line or add it
    if grep -qE "^$1=" "$ENV_FILE"; then
        sed -i "s#^$1=.*#$1=$2#" "$ENV_FILE"
    else
        echo "$1=$2" >> "$ENV_FILE"
    fi
}

case "${1:-}" in
tunnel)
    URL=http://127.0.0.1:11435
    # drop dead tunnels quickly so a reconnect can take the port again
    printf 'ClientAliveInterval 30\nClientAliveCountMax 3\n' > /etc/ssh/sshd_config.d/elix-tunnel.conf
    systemctl reload ssh
    set_env OLLAMA_URL "$URL"
    set_env ELIX_AI_TIMEOUT 90
    systemctl stop ollama       # frees the server's CPU and RAM
    ;;
local)
    URL=http://localhost:11434
    set_env OLLAMA_URL "$URL"
    set_env ELIX_AI_TIMEOUT 240
    systemctl start ollama
    ;;
*)
    echo "Usage: sudo bash deploy/model-source.sh tunnel|local"; exit 1 ;;
esac

systemctl restart elix
sleep 2
echo "Elix now uses the model at $URL"
if curl -fsS "$URL/api/tags" >/dev/null 2>&1; then
    echo "The model server answers."
else
    echo "The model server does NOT answer yet"
    [ "$1" = tunnel ] && echo "(start deploy\\tunnel.ps1 on the PC)"
fi
