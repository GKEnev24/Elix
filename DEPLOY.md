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
| Update the code | `cd /opt/elix && sudo -u elix git pull && sudo -u elix .venv/bin/pip install -r requirements.txt && sudo -u elix .venv/bin/flask --app run db upgrade && sudo systemctl restart elix` |
| Backup | `sudo -u postgres pg_dump -Fc elix > elix.dump` |
| Demo password | `grep DEMO_PASSWORD /opt/elix/.env` (as root) |

## Costs and safety

- Stop the VM when it is not needed (Azure portal, or `az vm deallocate`); a stopped
  VM costs only its disk and IP. Turn on auto-shutdown.
- After the install, restrict SSH (port 22) to your own IP in the VM's networking rules.
- Never open 5432 (PostgreSQL) or 11434 (Ollama). Never commit `.env` or the `.pem` key.
- The first AI request after a restart loads the model and can take a minute; the
  service warms it up at start (`ELIX_AI_WARMUP=1`).
