# Pradeep Selladurai — Portfolio Agentic

Live site: [pradeepselladurai.me](https://pradeepselladurai.me) · Static crawlable view: [/profile](https://pradeepselladurai.me/profile) · LLM summary: [/llms.txt](https://pradeepselladurai.me/llms.txt)

An interactive 3D and voice portfolio backed by an SQLite knowledge graph and a remote MCP server. Visitors can talk to it over real-time audio, type fast text queries, inspect live UI panels, or point another AI agent at `/mcp` and `/llms.txt`.

---

## Screenshots

### Desktop

| Entry Screen | 3D Stage & Composer | Featured Systems Slate |
| :---: | :---: | :---: |
| ![Intro entry screen](./docs/images/01_landing_entry.png) | ![Desktop 3D stage with compact composer](./docs/images/02_3d_stage_overview.png) | ![Frameless GenUI featured projects slate](./docs/images/03_genui_featured_projects.png) |
| Voice-first entry with silent browse option | Three.js TV-head character and morphing `ılı` ⇄ `↑` input | Left-stage project list with zero overlap on the avatar |

![Compact active voice call pill](./docs/images/04_desktop_voice_pill.png)
*Active voice call bar (`236 × 43px` on desktop) — keyboard switch, live status dot, pause/resume, and end button.*

### Mobile (`390×844`)

| Idle Mobile Stage | Expanded Reply Card |
| :---: | :---: |
| <img src="./docs/images/05_mobile_stage.png" alt="Mobile stage with stacked wordmark and unclipped avatar" width="280" /> | <img src="./docs/images/06_mobile_reply_card.png" alt="Mobile warm frosted stone reply card with Hide toggle" width="280" /> |
| Stacked `PRADEEP / SELLADURAI` header, `Resume ↗`, `Menu` popover, full TV bezel framing | Centered `^ Show reply` / `⌄ Hide` chip and warm frosted stone reply sheet |

---

## How It Works

```text
Mic (16 kHz PCM)  ──▶ WS /audio   ──▶ Pipecat + RNNoise + Gemini Live ──▶ 24 kHz audio + barge-in stop
                                                                             │
Typed query       ──▶ POST /text  ──▶ Groq Qwen + deterministic fallback ────┼──▶ SessionManager (1 session)
                                                                             │
GenUI & trace     ◀── GET /events ──▶ Session-scoped SSE stream ─────────────┘

AI clients / bots ──▶ /mcp, /llms.txt, /llms-full.txt, /api/okf/* ──────────▶ SQLite + WAL + FTS5 graph (OKF)
```

- **LLMs handle wording and intent.** Routing, session memory, visibility checks, rate limits, email sending, and tool fallbacks run in normal Python code.
- **One session across voice and text.** Switching from voice to typing keeps the conversation history and compressed summary.
- **Public vs private separation.** Public endpoints only read `visibility="public"` nodes. Imported facts default to `visibility="draft"` and require a Bearer token to read private nodes, create writes, or promote drafts.

---

## Features

### 1. JD Fit Analyzer (`POST /api/fit-analyze`)
Paste a job description from the top bar (**`JD Fit`** on desktop, **`Menu → JD Fit Analyzer`** on mobile) to check fit against verified public data only.
- Combines FTS5 keyword search (`query_knowledge(..., scope="public")`) with public `Project`, `Skill`, `Certification`, `OpenSourcePR`, and `Experience` nodes.
- Returns structured JSON via Groq (`target_role`, `fit_tier`, `summary`, `matched_evidence` linked by `okf_id`, `gaps_or_ramps`, and `recommended_deep_dives`).
- Prompt enforces honest gaps (instead of inflating fit) and keeps private Elverve repos undisclosed.
- Falls back to deterministic keyword matching if `GROQ_API_KEY` is unset.

### 2. Real-Time Trace Inspector (`TRACE`)
A collapsed-by-default native HTML `popover` (`#traceDrawer`) in the desktop header (hidden on `<= 640px` mobile to keep navigation uncluttered).
- Updates live over SSE (`trace_update` events) for text, voice, and fit-analysis turns.
- Shows **Track** (`text` / `voice`), **Measured Latency** (`ms` or `Live stream`), **Model**, **State**, **Tools Invoked**, and **OKF Nodes Retrieved**.
- Turns the `TRACE` indicator active once the first turn completes.

### 3. Typed Knowledge Graph (OKF — SQLite + WAL + FTS5)
Lives in `base_pipeline/backend/core/okf/` and persists in the `oci_okf_data` Docker volume.
- **Node types:** `Person`, `Project`, `Skill`, `Concept`, `Experience`, `Certification`, `OpenSourcePR`, `GitHubRepo`, `LogEntry`, `MemoryFact`.
- **Visibility gating:** `public`, `private`, and `draft`. All public routes, `/text`, `/audio`, `/api/fit-analyze`, and unauthenticated `/mcp` reads are locked to `scope="public"`.
- **GitHub sync (`sync.py`):** Periodically refreshes recent public repos (`limit=12`) and live statuses of already-seeded `OpenSourcePR` nodes (never fabricates PRs).
- **Draft importer (`importer.py`):** `POST /api/okf/import` extracts structured facts from raw notes or chat transcripts via Groq and saves every new node as `visibility="draft"` until manually promoted.

### 4. Remote MCP Server (`pradeep-okf-brain`)
Exposes the knowledge graph over both **Streamable HTTP** (`POST /mcp`) and **SSE** (`GET /mcp`, `POST /mcp/messages`, capped at 20 concurrent sessions).
- **Public read tools:** `okf_search`, `okf_get_entity`
- **Admin tools (`Authorization: Bearer <OKF_ADMIN_TOKEN>`):** `okf_upsert_node`, `okf_add_edge`, `okf_log_now`, `okf_list_drafts`, `okf_promote_draft`
- Also serves `/api/okf/openapi.json` for ChatGPT Actions and connects directly to Antigravity, Claude, and other MCP clients (see [docs/MULTI_AGENT_SETUP.md](./docs/MULTI_AGENT_SETUP.md)).

### 5. Dual-Track Voice & Text Continuity
- **Voice (`WS /audio`):** FastAPI WebSocket + Pipecat (`>=1.7.0,<2.0.0`) + RNNoise + Gemini Live (`gemini-3.1-flash-live-preview`). Streams `16 kHz` PCM in and `24 kHz` out, flushes playback on barge-in (`InterruptionFrame`), and pauses cleanly after inactivity.
- **Text (`POST /text`):** Groq (`qwen/qwen3.8-27b`) via `AsyncOpenAI` with `<think>` tag stripping and deterministic tool fallbacks so UI panels still open even when the LLM skips a tool call.
- **Shared memory:** Both tracks read and write the same per-session `SessionManager` (including compressed conversation summaries).
- **Context-aware dock:** Starting via *"Talk with me"* keeps `×` returning to a compact **`[ ⌨  (ılı Talk) ]`** pill; starting via *"Explore silently"* or switching to `⌨` returns to **`[ Ask anything...  (ılı) ]`**.

### 6. GenUI Slates & In-Scene CRT Screen
- Tool calls render structured panels (featured projects, experience timeline, skills, GitHub activity, certifications, contact form, JD Fit results) over `GET /events` SSE with deduplication.
- Desktop shows a frameless left-stage panel with zero overlap over the avatar; mobile renders a warm frosted stone sheet. New voice or text turns auto-dismiss stale slates.
- The Three.js character's `1024×1024` canvas monitor (`tvScreenManager.js`) displays live dialogue text, status, and verified certification badges inside the 3D scene.

### 7. SEO, GEO & Static Fallback
- `/profile` renders a plain, crawlable HTML dossier (experience, projects, PRs, certifications, FAQs) with Schema.org JSON-LD `@graph`.
- Serves `/llms.txt`, `/llms-full.txt`, `/robots.txt`, `/sitemap.xml`, Open Graph image (`og-image.png`), and a `<noscript>` summary on `/` for search and AI crawlers.

### 8. Contact Form & Resume Dispatch
- `POST /api/contact` sends inquiries straight to `SENDER_EMAIL` with `Reply-To` set to the visitor's email.
- `POST /api/resume` attaches and emails the resume PDF.
- Both run `smtplib` (`smtp.gmail.com:587` + STARTTLS) inside worker threads (`asyncio.to_thread`) so active voice audio never stalls, protected by per-IP sliding-window rate limits.

---

## Endpoints

### Web & Conversational Routes
| Method | Path | Notes |
| :--- | :--- | :--- |
| `GET` | `/` | Main 3D + voice/text app (`Cache-Control: no-cache`) |
| `GET` | `/profile` | Static HTML profile (experience, projects, PRs, certs, FAQs, JSON-LD) |
| `GET` | `/health` | Container health check |
| `GET` | `/events` | Session-scoped SSE stream for GenUI slates and trace updates |
| `POST` | `/text` | Text agent query (Groq + deterministic tool fallback) |
| `WS` | `/audio` | Live voice pipeline (Gemini Live + Pipecat) |
| `POST` | `/api/fit-analyze` | Matches a job description strictly against public OKF nodes |
| `POST` | `/api/contact` | Sends contact email to `SENDER_EMAIL` |
| `POST` | `/api/resume` | Emails resume PDF to visitor |

### Knowledge Graph, MCP & Crawler Routes
| Method | Path | Auth | Notes |
| :--- | :--- | :--- | :--- |
| `GET` | `/llms.txt` | Public | Concise Markdown summary for LLMs |
| `GET` | `/llms-full.txt` | Public | Extended technical profile dossier |
| `GET` | `/robots.txt`, `/sitemap.xml` | Public | Search & AI crawler directives |
| `GET` | `/api/okf/public` | Public | Full public graph JSON |
| `POST` | `/api/okf/query` | Public (Bearer for private/draft) | FTS5 + graph neighbor query |
| `GET` | `/api/okf/openapi.json` | Public | OpenAPI schema for ChatGPT Actions |
| `POST` / `GET` | `/mcp`, `/mcp/messages` | Public read / Bearer write | Remote MCP (Streamable HTTP + SSE) |
| `POST` | `/api/okf/nodes`, `/api/okf/edges` | Bearer `OKF_ADMIN_TOKEN` | Create or update nodes/edges |
| `GET` / `POST` | `/api/okf/drafts`, `/api/okf/drafts/{id}/promote` | Bearer `OKF_ADMIN_TOKEN` | Review and promote `draft` memories |
| `POST` | `/api/okf/import`, `/api/okf/sync` | Bearer `OKF_ADMIN_TOKEN` | Distill text into drafts / trigger GitHub sync |

---

## UI Details

- **Desktop header:** `PRADEEP SELLADURAI`, `GitHub`, `LinkedIn`, `Resume ↗`, `JD Fit`, `Trace`, `Contact`.
- **Mobile header (`<= 640px`):** Stacked `PRADEEP` / `SELLADURAI` wordmark, `Resume ↗`, and a `Menu` popover with `44px` touch rows (`GitHub`, `LinkedIn`, `JD Fit Analyzer`, `Contact`).
- **Bottom dock:**
  - **Idle / text composer:** `[ Ask anything...  (ılı) ]` (`420px` max width). Empty button starts voice (`ılı`); typing morphs it into send (`↑`).
  - **Active voice call bar:** `[ ⌨  • Listening…  (❚❚) (×) ]` (`225–236 × 43px`).
  - **Context-aware resting mode:** Entering via *"Talk with me"* makes `×` return to a compact **`[ ⌨  (ılı Talk) ]`** pill (`123 × 43px`). Entering via *"Explore silently"* or tapping `⌨` makes `×` return to the text composer.
- **GenUI slates:** Frameless left-stage panel on desktop (no overlap over the avatar) and warm frosted stone sheet on mobile. New turns automatically dismiss stale slates.
- **Mobile transcript toggle:** Hidden at idle; reveals as a centered **`^ Show reply`** / **`⌄ Hide`** chip after the first message, expanding into a warm frosted stone card.
- **Responsive portrait camera:** Uses horizontal-FOV calibration, unclamped `OrbitControls` distance (`1.5–8.0`, zoom disabled), and a single versioned ES module import (`./avatar.js?v=105`) so mobile browsers don't run stale cached code.

---

## Project Structure

```text
portfolio_agentic/
├── AGENTS.md                        # Invariants and quick-start guide for AI coding agents
├── docs/
│   ├── MULTI_AGENT_SETUP.md         # Connecting Antigravity, Claude, ChatGPT, Grok
│   ├── PROJECT_ANALYSIS_AND_OPS.md  # Architecture notes and operations runbook
│   └── images/                      # Current UI screenshots
├── deploy/oci/
│   ├── docker-compose.yml           # portfolio + caddy + persisted okf_data volume
│   ├── Caddyfile                    # Auto-HTTPS, unbuffered /events* & /mcp*, WS proxy
│   └── DEPLOY_OCI.md                # Full Oracle Cloud setup and troubleshooting
└── base_pipeline/
    ├── Dockerfile                   # Single-worker python:3.11-slim image
    ├── requirements.txt
    ├── .env.example
    ├── run.py
    ├── backend/
    │   ├── app.py                   # FastAPI entrypoint
    │   ├── config.py                # Environment variables & paths
    │   ├── core/
    │   │   ├── connection_registry.py
    │   │   ├── session_manager.py
    │   │   ├── rate_limiter.py
    │   │   ├── okf/                 # store, seed, sync, security, api, mcp_server, seo, fit_analyzer, importer
    │   │   └── services/            # data_service, github_service, email_service
    │   ├── text/                    # Groq text agent, prompts, tools
    │   ├── voice/                   # Pipecat + Gemini Live pipeline, prompts, tools
    │   └── data/                    # Static JSONs (certifications, FAQs, fallbacks)
    └── frontend/
        ├── index.html
        ├── css/style.css
        └── js/                      # main.js, avatar.js, tvScreenManager.js, gemini-client.js, media-handler.js
```

---

## Run Locally

```bash
git clone https://github.com/Cyberpradeep/portfolio_agentic.git
cd portfolio_agentic

python -m venv base_pipeline/venv
# Windows PowerShell: .\base_pipeline\venv\Scripts\Activate.ps1
# Linux / macOS:      source base_pipeline/venv/bin/activate

pip install -r base_pipeline/requirements.txt
cp base_pipeline/.env.example base_pipeline/.env
```

Add `GEMINI_API_KEY` and `GROQ_API_KEY` to `base_pipeline/.env`, then run:

```powershell
# Windows PowerShell
$env:PYTHONPATH="base_pipeline\backend"
.\base_pipeline\venv\Scripts\python.exe .\base_pipeline\backend\app.py
```

```bash
# Linux / macOS
PYTHONPATH=base_pipeline/backend python3 base_pipeline/backend/app.py
```

Open `http://localhost:8000` (or the `PORT` set in `base_pipeline/.env`).

---

## Environment Variables

| Variable | Required | Notes |
| :--- | :--- | :--- |
| `GEMINI_API_KEY` | Yes (voice) | Gemini Live API key |
| `MODEL` | No | Default: `gemini-3.1-flash-live-preview` |
| `VOICE_ID` | No | Default: `Puck` |
| `GROQ_API_KEY` | Yes (text) | Groq API key for typed chat and fit analysis |
| `GROQ_MODEL` | No | Default: `qwen/qwen3.8-27b` |
| `ALLOWED_ORIGINS` | Prod | Set to `https://pradeepselladurai.me` on OCI |
| `SENDER_EMAIL` | Optional | Gmail address used for contact & resume SMTP |
| `SENDER_PASSWORD` | Optional | **16-char Gmail App Password** (not your login password, no spaces) |
| `GITHUB_PAT` | Optional | Raises GitHub REST API limit from 60 to 5000 req/hr |
| `OKF_ADMIN_TOKEN` | Prod | Bearer token for private reads, writes, imports, and draft promotion |
| `PUBLIC_SITE_URL` | Prod | Canonical URL for SEO/GEO endpoints (`https://pradeepselladurai.me`) |

Never commit `.env`, `base_pipeline/backend/data/okf/`, or `*.db*`.

---

## Deploy on Oracle Cloud Free Tier (OCI)

Currently hosted on an Always Free **`VM.Standard.E2.1.Micro`** (`1 OCPU`, `1 GB RAM + 2 GB swap`, Ubuntu 24.04) with Docker Compose and **Caddy** for automatic HTTPS/WSS (required for browser microphone access) and unbuffered `/events*` + `/mcp*` streaming.

Keep `--workers 1` in `Dockerfile` and `run.py` — `SessionManager`, `ConnectionRegistry`, rate limiters, and MCP SSE sessions live in process memory.

```bash
# Rebuild and redeploy after pushing to main
cd ~/portfolio_agentic && git pull origin main && cd deploy/oci && docker compose up -d --build && docker compose ps

# Reload container after editing .env only (no rebuild needed)
cd ~/portfolio_agentic/deploy/oci && docker compose up -d --force-recreate portfolio
```

See [deploy/oci/DEPLOY_OCI.md](./deploy/oci/DEPLOY_OCI.md) for full provisioning, firewall rules, swap setup, and backups.

---

## Notes & Constraints

- `base_pipeline/frontend/js/tvScreenManager.js` is intentionally frozen unless changing the 3D CRT display itself.
- Work associated with Elverve (`Enterprise Multi-Agent L1 IT Support & SOP Governance Platform`, `Hospital Voice AI Assistant`, `AI Voice Screening`) intentionally keeps `github_url = null` and omits client identities or internal codenames.
- `seed.py` only seeds an empty database. Updating `seed.py` will not overwrite existing rows inside the persisted `oci_okf_data` volume.
- More docs: [AGENTS.md](./AGENTS.md) · [docs/MULTI_AGENT_SETUP.md](./docs/MULTI_AGENT_SETUP.md) · [docs/PROJECT_ANALYSIS_AND_OPS.md](./docs/PROJECT_ANALYSIS_AND_OPS.md)

---

## License

MIT
