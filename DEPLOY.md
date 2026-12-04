# Deploying Elix on an Azure VM (no Docker)

Tested layout: Ubuntu 24.04 VM, 4 vCPU / 16 GB RAM, ports 80 and 443 open,
a DNS name label on the public IP (here `elix-galin.spaincentral.cloudapp.azure.com`).

## Install

```bash
ssh -i elix-key.pem azureuser@<dns-name>
sudo git clone -b ccr-a0aa3a3c-pf92bq https://github.com/GKEnev24/Elix /opt/elix
cd /opt/elix
sudo bash deploy/setup.sh <dns-name>
```

The script installs PostgreSQL, Ollama (model `gemma3:4b`), Caddy and the Python
packages, runs the migrations, creates the restricted `elix_app` database role,
seeds the demo account, and starts Elix as the `elix` systemd service behind Caddy
(automatic HTTPS). At the end it prints the demo login. The pull of the model
(about 3 GB) takes a few minutes. Running it again is safe.

If the repository is private, clone with a personal access token or copy the
folder with `scp`.

## Daily use

| Task | Command |
|---|---|
| App status / logs | `systemctl status elix`, `journalctl -u elix -f` |
| Restart | `sudo systemctl restart elix` |
| Update the code | `cd /opt/elix && sudo GIT_SSH_COMMAND="ssh -i /root/.ssh/elix_deploy" git pull && sudo chown -R elix:elix /opt/elix && sudo -u elix .venv/bin/pip install -r requirements.txt && sudo -u elix .venv/bin/flask --app run db upgrade && sudo systemctl restart elix` (first time: `sudo git config --global --add safe.directory /opt/elix`) |
| Backup | `sudo -u postgres pg_dump -Fc elix > elix.dump` |
| Demo password | `grep DEMO_PASSWORD /opt/elix/.env` (as root) |

## Costs and safety

- Stop the VM when it is not needed (Azure portal, or `az vm deallocate`); a stopped
  VM costs only its disk and IP. Turn on auto-shutdown.
- After the install, restrict SSH (port 22) to your own IP in the VM's networking rules.
- Never open 5432 (PostgreSQL) or 11434 (Ollama). Never commit `.env` or the `.pem` key.
- The first AI request after a restart loads the model and can take a minute; the
  service warms it up at start (`ELIX_AI_WARMUP=1`).

## Slow or missing AI answers

On a CPU-only VM one AI answer can take a minute or more. `.env` therefore sets
`ELIX_AI_TIMEOUT=240` (seconds), `ELIX_AI_KEEP_ALIVE=24h` (keep the model loaded)
and `AI_MAX_CONCURRENT=1`. If the chat says it cannot answer, look at
`sudo journalctl -u elix -n 40 --no-pager | grep -i model`.

## AI on a PC with a GPU (recommended for the defence)

The server has no GPU, so answers take minutes. A PC with an NVIDIA GPU answers in seconds.

1. On the PC: install Ollama and `ollama pull gemma3:4b`. Keep the PC awake and online.
2. On the PC, install the tunnel as a background task once (PowerShell). It starts at every
   Windows sign-in, runs hidden, waits for Ollama and reconnects by itself:
   `powershell -ExecutionPolicy Bypass -File deploy\tunnel-service.ps1 -Key C:\path\elix.pem -NoSleep`
   (`-Status` shows the state and the last log lines, `-Remove` uninstalls it,
   `-NoSleep` stops the PC from sleeping while plugged in).
   To run it in a window instead: `powershell -ExecutionPolicy Bypass -File deploy\tunnel.ps1 -Key C:\path\elix.pem`
3. On the server (once): `sudo bash deploy/model-source.sh tunnel`

Back to the server's own model: `sudo bash deploy/model-source.sh local`.
While the tunnel is down the chat shows its "cannot answer" message, nothing else breaks.
