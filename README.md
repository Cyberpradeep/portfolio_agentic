# Pradeep Selladurai — 3D Conversational Portfolio (`v1`)

> **A portfolio you don't scroll — you talk to it.**  
> Real-time Gemini Live voice dialogue, sub-second Groq text queries, deterministic tool orchestration, and a 3D Three.js character whose TV screen reacts to the conversation.

---

## Core Thesis

Most AI portfolios are static wrappers or unconstrained chatbots. This system separates **conversation** from **control**:

```text
  Mic (16 kHz PCM) ──▶ WS /audio ───▶ Pipecat + RNNoise + Gemini Live ──▶ 24 kHz Audio + Barge-in Flush
                                                                              │
  Typed / Chips ─────▶ POST /text ──▶ Groq Qwen + Deterministic Fallback ─────┼──▶ SessionManager (Unified Context)
                                                                              │
  Browser GenUI ◀───── GET /events ─▶ Session-Scoped SSE Queue ◀──────────────┘
```

- **LLMs handle intent and synthesis.** Deterministic backend state (`SessionManager`, `ConnectionRegistry`, tool fallbacks, and REST endpoints) handles routing, context continuity, and side effects.
- **Zero-mic friendly.** Visitors can enter immediately via **"Talk with me"** (voice-first) or **"Explore silently"** (text + GenUI mode).

---

## Inside the Experience

| 01 // Studio Entry | 02 // 3D Stage & Spatial TV | 03 // Live GenUI Slates |
| :---: | :---: | :---: |
| <img src="./docs/images/01_landing_entry.png" alt="Landing Entry" width="100%" /> | <img src="./docs/images/02_3d_stage_overview.png" alt="3D Stage Overview" width="100%" /> | <img src="./docs/images/03_genui_featured_projects.png" alt="GenUI Featured Projects" width="100%" /> |
| Audio-unlocked editorial intro with silent browse fallback | Three.js `tv_man_titan` with a `1024×1024` dynamic CRT face | Side slates for projects, skills, GitHub commits, and credentials |

---

## Engineering Highlights

| Subsystem | Implementation | Why It Matters |
| :--- | :--- | :--- |
| **Voice Track** | FastAPI WebSocket + Pipecat + Gemini Live (`gemini-3.1-flash-live-preview`) + RNNoise | Bidirectional PCM streaming with instant browser audio flush on `InterruptionFrame` |
| **Text Track** | Groq (`qwen/qwen3.8-27b`) + `<think>` sanitizer + deterministic tool fallback | Fast typed responses without draining Gemini Live quotas; GenUI slates never silently skip |
| **Unified Memory** | Per-session `SessionManager` + `SummaryAppliedEvent` persistence | Voice ↔ text handoffs preserve context and compressed summaries across pause/resume |
| **3D & TV Canvas** | Three.js (`0.176.0`), Meshopt-compressed `.glb`, `1024×1024` HTML5 Canvas texture | Projects verified credentials directly onto the in-scene monitor during dialogue |
| **Live Integrations** | GitHub REST v3 (5-min TTL cache), deterministic `/api/contact` & `/api/resume` | Real latest commits, open-source PRs, and SMTP PDF resume dispatch |
| **Abuse Guard** | Sliding-window IP rate limiter + max concurrent WebSocket cap | Protects live inference keys on public cloud deployments |

---

## Repository Map

```text
portfolio_agentic/
├── app.py                        # Root ASGI entrypoint
├── base_pipeline/
│   ├── backend/
│   │   ├── app.py                # FastAPI gateway (/audio, /text, /events, /api/contact, /api/resume)
│   │   ├── config.py             # Env configuration & rate-limit settings
│   │   ├── core/                 # SessionManager, ConnectionRegistry, RateLimiter, Data/GitHub/Email services
│   │   ├── voice/                # Pipecat + Gemini Live pipeline, prompts, and voice tools
│   │   ├── text/                 # Groq Qwen text agent, prompts, and text tools
│   │   └── data/                 # Structured portfolio knowledge base (JSON)
│   ├── frontend/                 # Three.js stage, TV screen canvas, Web Audio worklet, GenUI slates
│   ├── Dockerfile                # Single-worker ARM64/x86_64 production image
│   └── run.py                    # Local / AppSail runner
└── deploy/oci/                   # Oracle Cloud Always Free (Ampere A1) Caddy + Docker Compose guide
```

---

## Run Locally

```bash
git clone https://github.com/Cyberpradeep/portfolio_agentic.git
cd portfolio_agentic

python -m venv base_pipeline/venv
# Windows: base_pipeline\venv\Scripts\activate
# Linux/macOS: source base_pipeline/venv/bin/activate
pip install -r base_pipeline/requirements.txt

cp base_pipeline/.env.example base_pipeline/.env
# Add GEMINI_API_KEY and GROQ_API_KEY inside base_pipeline/.env

python base_pipeline/run.py
```

Open `http://localhost:8000`.

---

## Deploy on Oracle Cloud Free Tier (OCI Ampere A1)

Browser microphone access requires **HTTPS / WSS**. The included [deploy/oci/](./deploy/oci/DEPLOY_OCI.md) setup pairs a single-worker container with **Caddy** for automatic Let's Encrypt TLS and unbuffered SSE streaming:

```bash
cd deploy/oci
PORTFOLIO_DOMAIN=your-domain.com docker compose up -d --build
```

Full step-by-step setup (VCN ports, `iptables`, `.env` production keys, and verification): **[deploy/oci/DEPLOY_OCI.md](./deploy/oci/DEPLOY_OCI.md)**.

---

## License

MIT
