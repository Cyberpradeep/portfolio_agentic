# Project Analysis & Operations Guide (`portfolio_agentic`)

> **Reference Date:** 2026-12-21  
> **Live Deployment:** `https://pradeep-twin.duckdns.org` (Oracle Cloud Always Free `VM.Standard.E2.1.Micro`, `1 OCPU`, `1 GB RAM + 2 GB swap`, Ubuntu 24.04 `x86_64`, Docker + Caddy)  
> **Audience:** Repository owner (Pradeep Selladurai) and AI engineering agents working on future updates.

---

## 1. Architecture Overview

```mermaid
flowchart LR
    Visitor["Browser (Desktop / Mobile)"] -->|"HTTPS / WSS / SSE"| Caddy["Caddy 2 (Auto-TLS)"]
    Agents["External Agents (Antigravity, Claude, ChatGPT, Grok)"] -->|"HTTPS + Bearer OKF_ADMIN_TOKEN"| Caddy
    Caddy -->|"Unbuffered /events* & /mcp*"| App["FastAPI Gateway (uvicorn --workers 1)"]
    Caddy -->|"HTTP + WS /audio"| App

    subgraph Runtime["Single-Worker Python 3.11 Container"]
        App --> Voice["Voice Track (Pipecat + Gemini Live)"]
        App --> Text["Text Track (Groq qwen/qwen3.8-27b)"]
        App --> Fit["Role Fit Analyzer (/api/fit-analyze)"]
        App --> OKFApi["OKF REST + /llms.txt + /openapi.json"]
        App --> MCP["Remote MCP (/mcp)"]
        Voice --> Mem["SessionManager + ConnectionRegistry (RAM)"]
        Text --> Mem
        Voice --> OKF["OKFStore (SQLite + WAL + FTS5)"]
        Text --> OKF
        Fit --> OKF
        OKFApi --> OKF
        MCP --> OKF
        Sync["Background Sync Loop (GitHub PRs/Repos + now.md)"] --> OKF
    end

    OKF --> Vol[("Docker Volume: oci_okf_data (/app/backend/data/okf/okf.db)")]
    Voice --> GeminiAPI["Google Gemini Live API"]
    Text --> GroqAPI["Groq API"]
    Sync --> GitHubAPI["GitHub REST API"]
    App --> SMTP["Gmail SMTP (contact/resume)"]
```

---

## 2. Multi-Perspective Engineering Analysis

### A. Systems & Architecture Perspective
- **Strengths:**
  - Clean separation across gateway (`app.py`), voice track (`voice/`), text track (`text/`), persistent graph (`core/okf/`), and external services (`core/services/`).
  - Unifying Voice and Text behind one `SessionManager` prevents split-brain memory when a visitor speaks, pauses, and types.
  - Choosing **SQLite + WAL + FTS5** over Neo4j/Postgres/vector DB containers keeps RSS tiny (`<15 MB` for OKF) and eliminates extra moving parts on a `1 GB` VM.
- **Structural Constraints:**
  - **Single-worker coupling (`Dockerfile:38-39`, `run.py:24`):** `SessionManager`, `ConnectionRegistry`, `SlidingWindowRateLimiter`, `VoiceConcurrencyGuard`, and MCP `_sse_sessions` are all in-process dictionaries. Running `--workers 2+` will immediately break cross-modality state sync and SSE routing.
  - **Dependency drift (`requirements.txt`):** `pipecat-ai[google,silero,rnnoise,soxr]` is unpinned. Local Windows venv ran `Pipecat 1.7.0` while Docker resolved `Pipecat 1.12.0`. An upstream breaking release could break container rebuilds unexpectedly.
  - **Client instantiation:** `importer.py` and `fit_analyzer.py` create a new `AsyncOpenAI(...)` client on every request instead of sharing a module-level singleton like `text/agent.py`.

### B. Security, Privacy & Confidentiality Perspective
- **Strengths:**
  - **Fail-closed admin auth (`core/okf/security.py`):** Constant-time `hmac.compare_digest` check; returns `503` if `OKF_ADMIN_TOKEN` is unset and `401` on invalid/missing headers.
  - **Database-level visibility isolation (`core/okf/store.py`):** `visibility IN (...)` is enforced on **both** node queries and edge joins (`ns.visibility` and `nd.visibility`), blocking indirect graph traversal leaks from `public` -> `private`/`draft`.
  - **Draft quarantine (`core/okf/importer.py`):** External LLM-extracted notes from `POST /api/okf/import` are forced into `visibility="draft"` and never appear publicly until promoted.
  - **Elverve NDA hygiene:** Public OKF nodes and fallback JSONs keep `github_url = null` on all Elverve projects and omit internal codenames/client identities.
  - **Git hygiene (`.gitignore`):** Whitelist-based `.gitignore` excludes `.env`, `data_staging/`, `base_pipeline/backend/data/okf/`, and `*.db*`.
- **Residual Risks (Prioritized):**

| Severity | Location | Issue | Recommended Fix |
|---|---|---|---|
| **High** | `base_pipeline/backend/app.py:325-346` | *(Fixed 2026-12-21)* `websocket.accept()` and session handling are now wrapped inside `try ... finally: if allowed: voice_guard.release(client_ip)` so failed accepts cannot leak slots. | Keep wrapped; add automated WS test later. |
| **High** | `base_pipeline/backend/core/rate_limiter.py:12-60` | *(Fixed 2026-12-21)* Added stale-key eviction (`_prune_stale` on 5-min interval / `max_keys`) and switched `get_client_ip()` to prefer `X-Real-IP` then rightmost `X-Forwarded-For`. | Verify edge proxy headers if moving behind Cloudflare. |
| **Medium** | `base_pipeline/backend/app.py:85-91` | `ALLOWED_ORIGINS` falls back to `["*"]` when unset in `.env`. | Set `ALLOWED_ORIGINS=https://pradeep-twin.duckdns.org` in OCI `.env`. |
| **Medium** | `base_pipeline/backend/core/services/email_service.py:39,76` | *(Fixed 2026-12-21)* Logs raw SMTP exceptions server-side and returns a generic error message instead of leaking raw exception strings to HTTP `502`. | Done. |
| **Medium** | `base_pipeline/backend/core/okf/mcp_server.py` | *(Fixed 2026-12-21)* Added `MAX_MCP_SSE_SESSIONS = 20` cap returning HTTP `429` when full. | Done. |
| **Medium** | `base_pipeline/requirements.txt:3` | *(Fixed 2026-12-21)* Constrained `pipecat-ai[google,silero,rnnoise,soxr]>=1.7.0,<2.0.0` (compatible with both local `1.7.0` and OCI `1.12.0`). | Optionally pin exact version when upgrading local venv. |
| **Medium** | `base_pipeline/backend/app.py:139` & `/events` | `session_id` is client-chosen without a server-issued signed token; guessing a `session_id` exposes that session's SSE events. | Issue cryptographically random `secrets.token_urlsafe(18)` session tokens (acceptable low risk for portfolio Q&A, worth hardening if adding sensitive user state). |

### C. Reliability, Performance & OCI `E2.1.Micro` Perspective
- **Why `E2.1.Micro` works today:**
  - `1 OCPU` + `1 GB RAM` + **`2 GB swap`** handles Uvicorn + SQLite WAL + Caddy cleanly for low-to-moderate traffic because inference runs remotely on Gemini/Groq APIs.
  - Docker layer caching keeps code-only rebuilds around `~15–30s` (`requirements.txt` cached).
- **Watchpoints:**
  - First-ever Docker build compiles/installs heavy audio deps (`build-essential`, `cmake`, `ffmpeg`, `portaudio19-dev`, `pipecat-ai`); without the `2 GB` swap file, OOM kill is likely.
  - Pipecat cold import takes `~12–15s` on Windows and several seconds in Docker; keep healthcheck `start_period: 20s` (or bump to `30s` if restart loops appear under CPU steal).
  - Unauthenticated GitHub API limits are `60 req/hr`. With `GITHUB_PAT` unset on OCI, `sync.py` running every 30 min across 8 PRs + repo pushes stays tight; setting a read-only `GITHUB_PAT` raises it to `5,000 req/hr`.
  - **OKF Persistence Gotcha:** `seed_okf_graph(okf_store)` only inserts rows when `count_nodes() == 0`. Updating `seed.py` in git and rebuilding Docker will **not** update already-seeded rows inside the `oci_okf_data` volume unless you run a force re-seed (see Section 4).

### D. AI / Agent Engineering Quality Perspective
- **What's strong:**
  - Real measured telemetry (`latency_ms`, `tools_called`, `okf_nodes_retrieved`, `track`, `model`, `state`) surfaced in the collapsed Trace Inspector drawer — zero fake benchmarks.
  - Honest maturity taxonomy (`deployed`, `elverve_internal_tested`, `elverve_client_developed_tested`, `experimental`, `learning`) embedded directly into prompts and OKF node metadata.
  - Multi-agent interoperability works across three standards simultaneously: **MCP** (`/mcp`), **OpenAPI 3.1** (`/api/okf/openapi.json`), and **`/llms.txt`**.
  - Tool-calling parity across Voice and Text (`query_knowledge`, `get_project_details`, `show_projects`, `show_skills`, `show_experience`, `show_certifications`, `get_github_activity`, `search_faq`, `send_contact_email`, `send_resume`).
- **Gaps to address later:**
  - `portfolio_faqs.json` is still searched via naive keyword scoring rather than SQLite FTS5 OKF nodes.
  - No automated **eval harness** yet (golden question set verifying zero Elverve URL leakage, accurate PR merged/open claims, and tool-selection precision across Groq model updates).
  - No persistent conversation analytics or anonymous failure-rate counters to observe real visitor drop-offs.

### E. Frontend, UX & 3D WebGL Perspective
- **What's strong:**
  - Clean warm-monochrome editorial frame free of starter-question clutter (`#promptSparks` and `.dock-green-divider` removed).
  - Native HTML `popover` Trace Inspector drawer (light-dismiss, `Esc` support, no z-index soup) and post-interaction `:user-invalid` validation on the JD Fit Analyzer.
  - Mobile `390x844` header, `Resume`, single-line `JD FIT`, `TRACE`, `Contact`, and bottom dock fit symmetrically within `x=12..378px` with zero horizontal overflow.
- **Watch items:**
  - `tvScreenManager.js:944` can emit `createRadialGradient` non-finite double warnings if rendered on an uninitialized frame (frozen by design; revisit only when unfreezing TV changes).
  - Bots directly requesting `/static/js/three/addons/...` without the `index.html` importmap cause harmless `404` lines in OCI logs.
  - `PREADEEP.pdf` filename carries an old typo (keep until replaced with an updated PDF and updated links across `index.html`, `config.py`, `voice/prompts.py`).

### F. Hiring / Forward Deployed Engineer (FDE) Signal
- **High signal already present:** Live self-hosted Voice+Text digital twin with real barge-in handling, bounded SQLite+FTS5 knowledge graph, remote MCP server, draft-review ingestion workflow, and honest Role Fit Analyzer that explicitly calls out real gaps rather than flattering blindly.
- **What elevates it further (Stage 3 candidates):**
  1. Small automated **eval suite** (`pytest` + golden prompts) posted transparently in repo README.
  2. Fixing the 4 code-level bugs above (`voice_guard` leak, `rate_limiter` pruning, `pipecat-ai` pin, `email_service` error redaction).
  3. **Draft Review CLI/UI** (admin-token-protected panel to inspect, approve, or discard `visibility="draft"` nodes imported from ChatGPT/Claude/Grok).
  4. **Updated resume PDF** replacing `PREADEEP.pdf` cleanly.
  5. Optional upgrade from `E2.1.Micro` to **OCI Ampere A1 (`2 OCPU / 12 GB RAM`)** when Hyderabad capacity opens up.

---

## 3. Running Locally

### Windows (PowerShell)
```powershell
cd d:\portfolio\portfolio_agentic
# Ensure base_pipeline\.env exists (copy from base_pipeline\.env.example if needed)
$env:PYTHONPATH="d:\portfolio\portfolio_agentic\base_pipeline\backend"
.\base_pipeline\venv\Scripts\python.exe .\base_pipeline\backend\app.py
```
- Uses `PORT` from `base_pipeline/.env` (default `8000`; local `.env` may use `8001`).
- Note: Cold start takes ~12–15s on Windows while `pipecat` initializes.

### Linux / macOS
```bash
cd portfolio_agentic
cp base_pipeline/.env.example base_pipeline/.env  # first time only
python3 -m venv base_pipeline/venv
source base_pipeline/venv/bin/activate
pip install -r base_pipeline/requirements.txt
PYTHONPATH=base_pipeline/backend python base_pipeline/backend/app.py
```

### Quick Local Verification
```bash
# JS syntax check
node --check base_pipeline/frontend/js/main.js
node --check base_pipeline/frontend/js/avatar.js
node --check base_pipeline/frontend/js/tvScreenManager.js
node --check base_pipeline/frontend/js/gemini-client.js

# Check public endpoints (replace 8001 with your PORT)
curl -s http://127.0.0.1:8001/health
curl -s http://127.0.0.1:8001/llms.txt | head -n 20
curl -s http://127.0.0.1:8001/api/okf/public | head -c 300
```

---

## 4. Production Deployment & Day-2 Operations (Oracle Cloud)

> Full initial provisioning steps live in [deploy/oci/DEPLOY_OCI.md](../deploy/oci/DEPLOY_OCI.md).

### SSH into Live OCI Server
```powershell
# Windows PowerShell
$KEY = (Get-ChildItem "$HOME\Downloads\ssh-key-*.key" | Sort-Object LastWriteTime -Descending | Select-Object -First 1).FullName
ssh -i $KEY ubuntu@129.225.78.163
```

### Routine Code Update & Rebuild (Safe — Preserves `.env` and `okf.db`)
```bash
cd ~/portfolio_agentic && git pull origin main && cd deploy/oci && docker compose up -d --build
```
Verify:
```bash
docker compose ps
docker compose logs --tail=40 portfolio
curl -fsS https://pradeep-twin.duckdns.org/health
curl -s https://pradeep-twin.duckdns.org/llms.txt | head -n 20
```

### Ensure `OKF_ADMIN_TOKEN` Exists (Idempotent — Never Duplicates)
```bash
grep -q '^OKF_ADMIN_TOKEN=' ~/portfolio_agentic/base_pipeline/.env || \
  python3 -c "import secrets; print('OKF_ADMIN_TOKEN=' + secrets.token_urlsafe(32))" >> ~/portfolio_agentic/base_pipeline/.env
```
View current token (keep private):
```bash
grep '^OKF_ADMIN_TOKEN=' ~/portfolio_agentic/base_pipeline/.env
```

### Force Re-Seed `okf.db` After Editing `seed.py`
Remember: rebuilding Docker alone does **not** overwrite existing rows inside `oci_okf_data`!
- **Option A — Re-seed in place (keeps custom/imported nodes intact, overwrites seeded IDs):**
  ```bash
  cd ~/portfolio_agentic/deploy/oci
  docker compose exec portfolio python -c "from core.okf.store import okf_store; from core.okf.seed import seed_okf_graph; print(seed_okf_graph(okf_store, force=True)); print(okf_store.stats())"
  ```
- **Option B — Full wipe & fresh seed (DELETES all runtime imported/draft nodes):**
  ```bash
  cd ~/portfolio_agentic/deploy/oci
  docker compose down
  docker volume rm oci_okf_data
  docker compose up -d
  ```

### Backup & Restore `okf.db`
```bash
# Hot SQLite backup (safe while container runs)
cd ~/portfolio_agentic/deploy/oci
docker compose exec portfolio python -c "import sqlite3; src=sqlite3.connect('/app/backend/data/okf/okf.db'); dst=sqlite3.connect('/tmp/okf_backup.db'); src.backup(dst); dst.close(); src.close()"
docker compose cp portfolio:/tmp/okf_backup.db ~/okf_backup_$(date +%F).db
```

### Trigger Manual GitHub + `now.md` Sync
```bash
TOKEN=$(grep '^OKF_ADMIN_TOKEN=' ~/portfolio_agentic/base_pipeline/.env | cut -d= -f2-)
curl -X POST https://pradeep-twin.duckdns.org/api/okf/sync \
  -H "Authorization: Bearer $TOKEN"
```

### Rollback to Previous Git Commit
```bash
cd ~/portfolio_agentic
git log --oneline -n 5
git checkout <PREVIOUS_COMMIT_HASH>
cd deploy/oci && docker compose up -d --build
```
*(Return to latest later with `git checkout main && git pull origin main && cd deploy/oci && docker compose up -d --build`.)*

### Quick Troubleshooting Checklist

| Symptom | Check | Fix |
|---|---|---|
| Text query says `401 - Invalid API Key` | `docker compose logs --tail=30 portfolio` | Fix `GROQ_API_KEY` in `~/portfolio_agentic/base_pipeline/.env`, then `docker compose up -d --force-recreate portfolio`. |
| Voice mic blocked in browser | Check URL starts with `https://` | Browsers require HTTPS for `getUserMedia`. Check `docker compose logs caddy`. |
| `/api/okf/query` owner scope returns `401` | Verify header matches `.env` | Check `Authorization: Bearer <OKF_ADMIN_TOKEN>` with no extra spaces/newlines. |
| Container OOM / slow build on `E2.1.Micro` | `free -h` | Ensure `2 GiB` swapfile is active (`sudo swapon --show`). |
| Updated `seed.py` not visible live | `oci_okf_data` persisted old rows | Run Option A force re-seed command above. |
| `git push` fails with `HTTP 408` (large assets) | Check PNG/GLB size | Push with `git -c http.postBuffer=524288000 push origin main`. |
| Local port conflict (`8001` already in use) | Check running python tasks | Stop old process before launching `app.py`. |
