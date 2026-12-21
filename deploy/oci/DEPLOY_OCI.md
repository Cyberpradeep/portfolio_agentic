# Deploying & Operating on Oracle Cloud Always Free (OCI)

This guide covers initial provisioning, production configuration, Stage 2 OKF + MCP setup, Day-2 rebuilds, backups, rollback, and troubleshooting.

> **Current live instance (Dec 2026):** `VM.Standard.E2.1.Micro` (`x86_64`, Ubuntu 24.04, `1 OCPU`, `1 GB RAM + 2 GB swap`), domain `https://pradeep-twin.duckdns.org`.  
> **Preferred upgrade:** `VM.Standard.A1.Flex` (`ARM64`, `2 OCPU`, `12 GB RAM` Always Free) whenever your OCI region has capacity.

---

## 1. Provision OCI Instance & Open Firewall Ports

1. Create an **Ubuntu 24.04** instance:
   - Preferred: **VM.Standard.A1.Flex** (`2 OCPU`, `12 GB RAM`).
   - Fallback (used live when A1 is out of capacity): **VM.Standard.E2.1.Micro** (`1 OCPU`, `1 GB RAM`) — **requires Step 3 swapfile below**.
2. Assign a public IPv4 address.
3. In **OCI Console → Networking → VCN → Security Lists → Default Security List**, add Ingress Rules:
   - `0.0.0.0/0` → TCP `80` (HTTP + ACME certificate challenge)
   - `0.0.0.0/0` → TCP `443` (HTTPS + WSS)
4. Open ports `80` and `443` in Ubuntu's host `iptables`:
   ```bash
   sudo iptables -I INPUT 1 -p tcp -m multiport --dports 80,443 -j ACCEPT
   sudo netfilter-persistent save || (sudo DEBIAN_FRONTEND=noninteractive apt-get update && sudo DEBIAN_FRONTEND=noninteractive apt-get install -y iptables-persistent && sudo netfilter-persistent save)
   ```

---

## 2. Configure Domain / Free Subdomain (Required for Browser Mic)

Browsers block microphone access (`getUserMedia`) on plain `http://` outside `localhost`. Point a domain or free subdomain (e.g., `DuckDNS` -> `pradeep-twin.duckdns.org`) A-record to your OCI VM's public IPv4.

---

## 3. Add Swap (Mandatory on `E2.1.Micro`) & Install Docker

```bash
# Add 2 GB swap so pip/Docker builds never OOM on 1 GB RAM
sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
free -h

# Install Docker Engine + Compose plugin
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker

# Clone repository
git clone https://github.com/Cyberpradeep/portfolio_agentic.git
cd portfolio_agentic
```

---

## 4. Configure Production Environment (`base_pipeline/.env`)

```bash
cp base_pipeline/.env.example base_pipeline/.env
nano base_pipeline/.env
```

Recommended production keys:
```env
GEMINI_API_KEY=your_gemini_key
MODEL=gemini-3.1-flash-live-preview
VOICE_ID=Puck

GROQ_API_KEY=your_groq_key
GROQ_MODEL=qwen/qwen3.8-27b

HOST=0.0.0.0
PORT=8000

# Security & Rate Limits (set ALLOWED_ORIGINS explicitly in production!)
ALLOWED_ORIGINS=https://pradeep-twin.duckdns.org
MAX_VOICE_SESSIONS=10
MAX_VOICE_SESSIONS_PER_IP=2
TEXT_RATE_LIMIT_PER_MIN=30
CONTACT_RATE_LIMIT_PER_MIN=5

# Stage 2 OKF & Multi-Agent Auth (generate with secrets.token_urlsafe(32))
OKF_ADMIN_TOKEN=your_generated_admin_token
OKF_READ_TOKEN=
NOW_MD_URL=
OKF_SYNC_INTERVAL_SECONDS=1800

# Optional Integrations
GITHUB_PAT=your_readonly_github_pat
GITHUB_USERNAME=Cyberpradeep
SENDER_EMAIL=your_gmail@gmail.com
SENDER_PASSWORD=your_gmail_app_password
```

Generate `OKF_ADMIN_TOKEN` safely (won't duplicate if already set):
```bash
grep -q '^OKF_ADMIN_TOKEN=' ~/portfolio_agentic/base_pipeline/.env || \
  python3 -c "import secrets; print('OKF_ADMIN_TOKEN=' + secrets.token_urlsafe(32))" >> ~/portfolio_agentic/base_pipeline/.env
```

---

## 5. First Build & Launch with Caddy Auto-HTTPS

```bash
cd ~/portfolio_agentic/deploy/oci
PORTFOLIO_DOMAIN=pradeep-twin.duckdns.org docker compose up -d --build
```

Verify containers and logs:
```bash
docker compose ps
docker compose logs --tail=50 portfolio
docker compose logs --tail=30 caddy
```

*(Note: `PORTFOLIO_DOMAIN` can also be stored in `deploy/oci/.env` so subsequent `docker compose up -d --build` commands automatically keep your domain configured.)*

---

## 6. Post-Deploy Verification

```bash
curl -fsS https://pradeep-twin.duckdns.org/health
curl -s https://pradeep-twin.duckdns.org/llms.txt | head -n 25
curl -s https://pradeep-twin.duckdns.org/api/okf/public | head -c 300
```

Browser checks on desktop (`1440x900`) and mobile (`390x844`):
- **"Explore silently"** -> ask about projects -> verify GenUI slate, no repo URLs on Elverve projects, and real latency in **Trace**.
- **"JD Fit"** -> test empty validation, then submit a real JD -> verify structured breakdown + updated **Trace**.
- **"Talk with me"** -> allow mic -> verify greeting plays, barge-in stops audio cleanly, and switching to Text pauses voice.
- **Contact / Resume** form -> verify real delivery response.

---

## 7. Day-2 Operations: Rebuild, Re-Seed, Backup & Rollback

### Standard Code Update & Rebuild (Keeps `.env` and `oci_okf_data` intact)
```bash
cd ~/portfolio_agentic && git pull origin main && cd deploy/oci && docker compose up -d --build
```

### Reload `.env` Changes Only (No Image Rebuild)
```bash
cd ~/portfolio_agentic/deploy/oci && docker compose up -d --force-recreate portfolio
```

### Force Re-Seed `okf.db` (Required Whenever `seed.py` Changes)
`seed_okf_graph()` only seeds when `okf.db` is empty, so updating `seed.py` alone won't overwrite existing rows inside `oci_okf_data`. Run:
```bash
cd ~/portfolio_agentic/deploy/oci
docker compose exec portfolio python -c "from core.okf.store import okf_store; from core.okf.seed import seed_okf_graph; print(seed_okf_graph(okf_store, force=True)); print(okf_store.stats())"
```

### Hot Backup of `okf.db`
```bash
cd ~/portfolio_agentic/deploy/oci
docker compose exec portfolio python -c "import sqlite3; s=sqlite3.connect('/app/backend/data/okf/okf.db'); d=sqlite3.connect('/tmp/okf_backup.db'); s.backup(d); d.close(); s.close()"
docker compose cp portfolio:/tmp/okf_backup.db ~/okf_backup_$(date +%F).db
```

### Full Clean Reset of `okf.db` (DELETES Runtime Drafts/Imports)
```bash
cd ~/portfolio_agentic/deploy/oci
docker compose down
docker volume rm oci_okf_data
docker compose up -d
```

### Rollback to Previous Commit
```bash
cd ~/portfolio_agentic
git log --oneline -n 5
git checkout <COMMIT_HASH>
cd deploy/oci && docker compose up -d --build
```

### Multi-Agent Connections
See [docs/MULTI_AGENT_SETUP.md](../../docs/MULTI_AGENT_SETUP.md) for copy-paste configs connecting Antigravity, Claude, ChatGPT Custom GPT Actions, and Grok to `https://pradeep-twin.duckdns.org/mcp` and `/api/okf/openapi.json`.
For full architectural analysis and known watch items, see [docs/PROJECT_ANALYSIS_AND_OPS.md](../../docs/PROJECT_ANALYSIS_AND_OPS.md).
