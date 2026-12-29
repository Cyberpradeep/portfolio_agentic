# AGENTS.md — Operational Guide for AI Agents

This file is the authoritative quick-start and invariant contract for any AI coding agent (Antigravity, Claude Code, Codex, Cursor, etc.) working inside `portfolio_agentic`.

## 1. Repository Map

```text
portfolio_agentic/
├── AGENTS.md                           # This agent contract
├── README.md                           # Public project overview
├── docs/
│   ├── PROJECT_ANALYSIS_AND_OPS.md     # Multi-perspective analysis + full runbook
│   └── MULTI_AGENT_SETUP.md            # Connecting Antigravity, Claude, ChatGPT, Grok
├── deploy/oci/
│   ├── docker-compose.yml              # Live OCI stack (portfolio + caddy + okf_data volume)
│   ├── Caddyfile                       # Auto-HTTPS, unbuffered /events* & /mcp*, WS proxy
│   └── DEPLOY_OCI.md                   # Provisioning, deploy, rebuild, backup, troubleshooting
└── base_pipeline/
    ├── Dockerfile                      # Single-worker uvicorn image (python:3.11-slim)
    ├── requirements.txt                # pipecat-ai pinned to >=1.7.0,<2.0.0
    ├── .env.example                    # Template for runtime env vars (.env is gitignored)
    ├── run.py                          # Standalone runner (workers=1)
    ├── backend/
    │   ├── app.py                      # FastAPI gateway (HTTP, SSE /events, WS /audio, routers)
    │   ├── config.py                   # Centralized env loading & path constants
    │   ├── core/
    │   │   ├── connection_registry.py  # In-memory WS/SSE/task registry (requires workers=1)
    │   │   ├── session_manager.py      # In-memory canonical Voice+Text session store
    │   │   ├── rate_limiter.py         # In-memory per-IP sliding window + VoiceConcurrencyGuard
    │   │   ├── okf/
    │   │   │   ├── store.py            # SQLite + WAL + FTS5 typed knowledge graph
    │   │   │   ├── seed.py             # Reconciled initial seed (runs only if DB empty)
    │   │   │   ├── sync.py             # GitHub repo/PR + optional NOW_MD_URL sync loop
    │   │   │   ├── security.py         # Fail-closed constant-time Bearer token auth
    │   │   │   ├── api.py              # /llms.txt, /api/okf/*, /api/okf/openapi.json
    │   │   │   ├── mcp_server.py       # Remote MCP (/mcp Streamable HTTP + GET SSE)
    │   │   │   ├── importer.py         # LLM distillation into visibility='draft' nodes
    │   │   │   └── fit_analyzer.py     # POST /api/fit-analyze JD matcher (public OKF only)
    │   │   └── services/
    │   │       ├── data_service.py     # OKF-first reader with legacy JSON fallback
    │   │       ├── github_service.py   # Cached GitHub REST client + PR status fetcher
    │   │       └── email_service.py    # Async-threaded Gmail SMTP contact & resume sender
    │   ├── text/                       # Groq secondary agent (prompts.py, tools.py, agent.py)
    │   ├── voice/                      # Pipecat + Gemini Live pipeline (prompts.py, tools.py, pipeline.py)
    │   └── data/                       # Static JSONs (certifications.json & portfolio_faqs.json still active)
    └── frontend/
        ├── index.html                  # Editorial UI shell, Trace popover, JD Fit nav trigger
        ├── css/style.css               # Monochrome editorial styling (mobile-tuned)
        └── js/
            ├── main.js                 # Dual-track UI, SSE, GenUI slates, Trace Inspector, Fit Analyzer
            ├── avatar.js               # Three.js scene & GLB loader
            ├── tvScreenManager.js      # FROZEN: Do NOT modify unless explicitly requested
            ├── gemini-client.js        # WS /audio client & reconnect/session logic
            └── media-handler.js        # AudioWorklet capture/playback + barge-in stop
```

## 2. Non-Negotiable Invariants

1. **Keep `base_pipeline/frontend/js/tvScreenManager.js` untouched** unless the user explicitly asks to change the 3D CRT TV screen.
2. **Keep `--workers 1`** in `Dockerfile` and `run.py`. `SessionManager`, `ConnectionRegistry`, `rate_limiter`, `VoiceConcurrencyGuard`, and MCP `_sse_sessions` live in process memory. Multiple workers will break Voice ↔ Text sync and SSE delivery.
3. **Never expose non-public OKF nodes.** Public endpoints (`/llms.txt`, `/api/okf/public`, unauthenticated `/api/okf/query`, `/api/fit-analyze`, `/text`, `/audio`, unauthenticated `/mcp`) MUST stay strictly `scope="public"`. New imported memories (`POST /api/okf/import`) MUST default to `visibility="draft"`.
4. **Never commit secrets or runtime state.** `.env`, `data_staging/`, `base_pipeline/backend/data/okf/`, and `*.db*` must stay gitignored.
5. **Respect Elverve NDA rules.** All Elverve-related projects (`elverve_l1_support_agent`, `hospital_voice_ai`, `ai_voice_screening`) MUST keep `github_url = None` publicly, omit internal codenames/client identities, and describe `Hospital Voice AI Assistant` honestly as developed & tested (not live clinic production).
6. **Check `modern-web-guidance`** before modifying HTML/CSS/client-side JS UI patterns.
7. **Remember `seed.py` idempotency.** `seed_okf_graph(okf_store)` only seeds when `count_nodes() == 0`. Changing `seed.py` will NOT overwrite existing rows in the persisted Docker volume `oci_okf_data` until you force re-seed or reset the volume.

## 3. Exact Run Commands

### Local Development (Windows PowerShell)
```powershell
# Note: uses PORT from base_pipeline/.env (default 8000; local dev may set 8001)
$env:PYTHONPATH="d:\portfolio\portfolio_agentic\base_pipeline\backend"
.\base_pipeline\venv\Scripts\python.exe .\base_pipeline\backend\app.py
```

### Local Development (Linux / macOS)
```bash
PYTHONPATH=base_pipeline/backend python3 base_pipeline/backend/app.py
```

### Syntax & Sanity Checks
```bash
# Frontend JS syntax
node --check base_pipeline/frontend/js/main.js
node --check base_pipeline/frontend/js/avatar.js
node --check base_pipeline/frontend/js/tvScreenManager.js
node --check base_pipeline/frontend/js/gemini-client.js

# Backend JSON integrity
python3 -c "import json, glob; [json.load(open(f, encoding='utf-8')) for f in glob.glob('base_pipeline/backend/data/*.json')]; print('JSON_OK')"

# Backend OKF seed test (safe temp DB)
OKF_DB_PATH=/tmp/okf_check.db OKF_ADMIN_TOKEN=dev-test \
  PYTHONPATH=base_pipeline/backend \
  python3 -c "from core.okf.store import okf_store; from core.okf.seed import seed_okf_graph; print(seed_okf_graph(okf_store, force=True)); print(okf_store.stats())"
```

### Production Rebuild on OCI (Existing Deployment)
```bash
cd ~/portfolio_agentic && git pull origin main && cd deploy/oci && docker compose up -d --build
docker compose ps
docker compose logs --tail=50 portfolio
```

## 4. Known Active Data Files vs Legacy Fallbacks

| File (`base_pipeline/backend/data/`) | Runtime Status |
|---|---|
| `certifications.json` | **Active** — read by `seed.py` and `data_service.get_certifications_data()` / `resolve_certification()` |
| `portfolio_faqs.json` | **Active** — read directly by `data_service.search_faqs()` |
| `achievements.json` | **Merged** — base dict enriched with live OKF `open_source_prs` & `milestones` |
| `about.json` | **Fallback + Base** — overridden by OKF `person:pradeep_selladurai` |
| `projects.json`, `experience.json`, `skills.json` | **Fallback only** — bypassed whenever `okf.db` has public nodes |

## 5. Remote MCP & Multi-Agent Endpoints

- Live URL: `https://pradeep-twin.duckdns.org`
- Public LLM overview: `GET /llms.txt`
- Public Graph JSON: `GET /api/okf/public`
- ChatGPT Actions OpenAPI: `GET /api/okf/openapi.json`
- Remote MCP: `POST /mcp` (Streamable HTTP) and `GET /mcp` + `POST /mcp/messages` (SSE)
- Auth header for owner-private reads & writes: `Authorization: Bearer <OKF_ADMIN_TOKEN>`

## 6. Known Gaps / Watch Items

- `ALLOWED_ORIGINS` defaults to `["*"]` when unset in `.env` — always set `ALLOWED_ORIGINS=https://pradeep-twin.duckdns.org` in OCI production.
- `tvScreenManager.js:944` can emit a non-finite `createRadialGradient` error under an unready canvas frame (frozen file; do not touch without request).
- `Pradeep_Selladurai_Resume.pdf` (single copy in `base_pipeline/frontend/`) replaced the old `PREADEEP.pdf` typo across `index.html`, `config.py`, `seo.py`, and `voice/prompts.py`.
- Hardening already applied (2026-12-21): `voice_guard` `try/finally` around `websocket.accept()`, `rate_limiter` stale-key pruning + rightmost `X-Forwarded-For`, generic `email_service` error messages, `MAX_MCP_SSE_SESSIONS = 20` cap, and `pipecat-ai>=1.7.0,<2.0.0` constraint.
