# Deploying v1 on Oracle Cloud Always Free (OCI Ampere A1)

Oracle Cloud's Always Free **VM.Standard.A1.Flex (ARM64)** tier is ideal for persistent WebSockets (`WS /audio`), SSE (`/events`), and Pipecat audio pipelines.

> **Do not use `VM.Standard.E2.1.Micro` (1 GB RAM)** — Pipecat, Silero/ONNX, and Uvicorn need more headroom. Use **Ampere A1** with `2 OCPU / 12 GB RAM` (or up to `4 OCPU / 24 GB RAM` free).

---

## 1. Provision OCI Instance & Open Firewall Ports

1. Create an **Ubuntu 22.04 / 24.04 (aarch64)** instance on **VM.Standard.A1.Flex** (`2 OCPU`, `12 GB RAM`).
2. Assign a public IPv4 address.
3. In **OCI Console → Networking → Virtual Cloud Networks → Security Lists → Default Security List**, add Ingress Rules for:
   - `0.0.0.0/0` → TCP port `80` (HTTP + ACME challenge)
   - `0.0.0.0/0` → TCP port `443` (HTTPS + WSS)
4. On the Ubuntu VM itself, open `80` and `443` (Oracle Ubuntu images ship with restrictive `iptables` rules by default):
   ```bash
   sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 80 -j ACCEPT
   sudo iptables -I INPUT 6 -m state --state NEW -p tcp --dport 443 -j ACCEPT
   sudo netfilter-persistent save
   ```

---

## 2. Configure Domain / Free Subdomain (Required for Browser Mic)

Browsers block `navigator.mediaDevices.getUserMedia` (microphone) on plain `http://` outside `localhost`.
Point a custom domain or free subdomain (e.g., `DuckDNS` or Cloudflare DNS with SSL mode **Full (Strict)** or DNS-only A record) to your OCI VM's public IPv4.

---

## 3. Install Docker & Clone Repository on VM

```bash
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker $USER
newgrp docker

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

# Security & Rate Limits
ALLOWED_ORIGINS=https://your-domain.com
MAX_VOICE_SESSIONS=10
MAX_VOICE_SESSIONS_PER_IP=2
TEXT_RATE_LIMIT_PER_MIN=30
CONTACT_RATE_LIMIT_PER_MIN=5

# Optional Integrations
GITHUB_PAT=your_github_pat
GITHUB_USERNAME=Cyberpradeep
SENDER_EMAIL=your_gmail@gmail.com
SENDER_PASSWORD=your_gmail_app_password
```

---

## 5. Build & Launch with Caddy Auto-HTTPS

```bash
cd deploy/oci
PORTFOLIO_DOMAIN=your-domain.com docker compose up -d --build
```

Check container status and logs:
```bash
docker compose ps
docker compose logs -f portfolio
docker compose logs -f caddy
```

---

## 6. Post-Deploy Verification

1. Health check:
   ```bash
   curl -fsS https://your-domain.com/health
   ```
2. Open `https://your-domain.com` in desktop & mobile browsers:
   - Test **"Explore silently"** → click a prompt chip → verify GenUI slate + Markdown text response.
   - Test **"Talk with me"** → allow microphone → verify greeting plays, barge-in stops audio cleanly, and switching to Text pauses voice.
   - Test **Contact / Resume** form → verify real delivery response.


---

## Stage 2 Upgrade: Persistent OKF Graph & Multi-Agent MCP

When deploying Stage 2 on Oracle Cloud:

1. Generate and add `OKF_ADMIN_TOKEN` to `~/portfolio_agentic/base_pipeline/.env`:
   ```bash
   python3 -c "import secrets; print('OKF_ADMIN_TOKEN=' + secrets.token_urlsafe(32))" >> ~/portfolio_agentic/base_pipeline/.env
   ```
2. Pull the latest code and rebuild with the persistent `okf_data` volume:
   ```bash
   cd ~/portfolio_agentic
   git pull origin main
   cd deploy/oci
   docker compose up -d --build
   ```
3. Verify OKF endpoints:
   ```bash
   curl -s https://pradeep-twin.duckdns.org/llms.txt | head -n 25
   curl -s https://pradeep-twin.duckdns.org/api/okf/public | head -c 300
   ```
4. See [docs/MULTI_AGENT_SETUP.md](../../docs/MULTI_AGENT_SETUP.md) to link Antigravity, Claude, ChatGPT Custom GPT Actions, and Grok to `https://pradeep-twin.duckdns.org/mcp` and `/api/okf/openapi.json`.
