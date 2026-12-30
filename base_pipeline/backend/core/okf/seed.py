import json
from pathlib import Path
from typing import Any, Dict, List

from config import DATA_DIR, PUBLIC_SITE_URL
from core.okf.store import OKFStore


def _load_json(filename: str) -> Any:
    path = Path(DATA_DIR) / filename
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}


def seed_okf_graph(store: OKFStore, force: bool = False) -> Dict[str, int]:
    """Deterministically seed the reconciled OKF knowledge graph."""
    store.initialize()
    if not force and store.count_nodes() > 0:
        return {"seeded_nodes": 0, "seeded_edges": 0, "already_populated": 1}

    nodes_added = 0
    edges_added = 0

    def put_node(**kwargs: Any) -> None:
        nonlocal nodes_added
        store.upsert_node(**kwargs)
        nodes_added += 1

    def link(src: str, rel: str, dst: str, weight: float = 1.0, metadata: Dict[str, Any] = None) -> None:
        nonlocal edges_added
        if store.add_edge(src, rel, dst, weight=weight, metadata=metadata):
            edges_added += 1

    # 1. Core Identity (Person)
    put_node(
        node_id="person:pradeep_selladurai",
        node_type="Person",
        title="Pradeep Selladurai",
        summary=(
            "Final-year B.E. CSE (Cyber Security) student at Muthayammal Engineering College "
            "(CGPA 8.4, graduating 2027) and Junior Software Engineer Intern at Elverve Technologies "
            "(since Jan 2026). Builds multi-agent workflows, deterministic execution tooling, LLM "
            "sandboxing/evaluation, and real-time voice apps (Gemini Live, Pipecat, LiveKit)."
        ),
        aliases=["Pradeep", "Prap", "Cyberpradeep", "Pradeep S"],
        attributes={
            "name": "Pradeep Selladurai",
            "title": "AI engineering student and intern building multi-agent and voice systems",
            "tagline": "Building multi-agent workflows, deterministic tool execution, and real-time voice apps.",
            "location": "Tamil Nadu, India",
            "email": "pradeepnaveen930@gmail.com",
            "github": "https://github.com/Cyberpradeep",
            "github_username": "Cyberpradeep",
            "linkedin": "https://www.linkedin.com/in/pradeepselladurai/",
            "portfolio_url": PUBLIC_SITE_URL,
            "education": {
                "degree": "B.E. Computer Science and Engineering (Cyber Security)",
                "institution": "Muthayammal Engineering College (Autonomous), Rasipuram, Tamil Nadu",
                "graduation_year": 2027,
                "cgpa": "8.4",
                "hsc_percentage": "87%",
                "hsc_school": "Government Higher Secondary School, Thandavarayapuram",
            },
            "target_roles": [
                "AI Engineer",
                "Agentic AI Engineer",
                "Voice AI Engineer",
                "Forward Deployed Engineer (FDE)",
                "Applied AI / LLM Engineer",
            ],
            "languages": ["English", "Tamil"],
            "image": "/static/assests/profile_image-sketch.jpg",
        },
        visibility="public",
        maturity="verified",
        source="reconciled_profile",
    )

    # 2. Experiences
    experiences = [
        {
            "node_id": "exp:elverve_intern",
            "title": "Junior Software Engineer Intern · Elverve Technologies",
            "summary": (
                "On-site internship starting January 2026 building enterprise multi-agent L1 IT "
                "support governance and deterministic execution pipelines, real-time Voice AI "
                "receptionist prototypes, outbound telephony candidate screening agents, and "
                "deterministic agent-development harnesses."
            ),
            "aliases": ["Elverve", "Elverve Technologies", "Junior Software Engineer Intern"],
            "attributes": {
                "company": "Elverve Technologies",
                "role": "Junior Software Engineer Intern",
                "period": "Jan 2026 – Present",
                "type": "On-site Internship",
                "location": "Tamil Nadu, India",
                "highlights": [
                    "Designed orchestration-onward deterministic execution pipelines separating LLM planning from LLM-free execution nodes.",
                    "Hardened SOP governance and endpoint automation with AST command sandboxing, RBAC, and cryptographic plan-hash HITL approval.",
                    "Built and debugged real-time Voice AI pipelines (Gemini Live, Pipecat, LiveKit, Deepgram, Sarvam, Exotel/Plivo).",
                    "Implemented PostgreSQL FOR UPDATE SKIP LOCKED concurrency guards and strict IST calling-window scheduling.",
                ],
                "confidentiality_note": "Client details and internal source repositories are private under NDA.",
            },
        },
        {
            "node_id": "exp:edunet_intern",
            "title": "AI/ML Intern · Edunet Foundation",
            "summary": (
                "Virtual AI/ML internship (June – July 2025) building and evaluating an ML-powered "
                "Email Spam Detection System with Scikit-learn and TF-IDF pipelines."
            ),
            "aliases": ["Edunet", "Edunet Foundation"],
            "attributes": {
                "company": "Edunet Foundation",
                "role": "AI/ML Intern",
                "period": "Jun 2025 – Jul 2025",
                "type": "Virtual Internship",
                "highlights": [
                    "Built an Email Spam Detection classifier using TF-IDF feature extraction and Scikit-learn models.",
                    "Evaluated precision/recall trade-offs to minimize false-positive ham classifications.",
                ],
            },
        },
    ]
    for exp in experiences:
        put_node(
            node_id=exp["node_id"],
            node_type="Experience",
            title=exp["title"],
            summary=exp["summary"],
            aliases=exp["aliases"],
            attributes=exp["attributes"],
            visibility="public",
            maturity="verified",
            source="reconciled_profile",
        )
        link("person:pradeep_selladurai", "WORKED_AT", exp["node_id"])

    # 3. Projects (strict NDA sanitization: github_url=None for all Elverve-related projects)
    projects: List[Dict[str, Any]] = [
        {
            "node_id": "proj:portfolio_agentic",
            "title": "Conversational 3D Agentic Portfolio",
            "aliases": ["portfolio_agentic", "Digital Twin", "3D Agentic Portfolio", "Titan TV Man Portfolio"],
            "summary": (
                "Dual-track Voice & Text AI Digital Twin anchored by an interactive Three.js "
                "CRT TV-head 3D avatar. Uses Pipecat + Gemini Live (gemini-3.1-flash-live-preview) "
                "for sub-second speech-to-speech interaction and Groq Qwen3 for text queries, backed "
                "by an SQLite+FTS5 OKF knowledge graph, remote MCP server, and Generative UI slates "
                "deployed on Oracle Cloud Always Free."
            ),
            "maturity": "deployed",
            "attributes": {
                "id": "portfolio_agentic",
                "name": "Conversational 3D Agentic Portfolio",
                "category": "Agentic AI & Voice",
                "status": "Deployed (Oracle Cloud Always Free)",
                "github_url": "https://github.com/Cyberpradeep/portfolio_agentic",
                "live_url": "https://pradeep-twin.duckdns.org",
                "tech_stack": [
                    "FastAPI", "Pipecat", "Gemini Live", "Groq", "Three.js",
                    "SQLite FTS5", "MCP", "Docker", "Caddy", "Oracle Cloud"
                ],
                "highlights": [
                    "Dual-track Voice (WebSocket PCM AudioWorklets + RNNoise + Gemini Live) & Text (SSE + Groq) unified under one session store.",
                    "Custom 1024x1024 procedural CRT canvas screen on a single-mesh WebGL GLB avatar.",
                    "Built-in OKF SQLite knowledge graph exposed via MCP, REST OpenAPI, and /llms.txt for multi-agent interoperability.",
                ],
            },
            "skills": ["skill:python", "skill:fastapi", "skill:pipecat", "skill:gemini_live", "skill:threejs", "skill:sqlite", "skill:docker", "skill:mcp"],
            "concepts": ["concept:context_hygiene", "concept:bounded_autonomy"],
        },
        {
            "node_id": "proj:elverve_l1_support_agent",
            "title": "Enterprise Multi-Agent L1 IT Support & SOP Governance Platform",
            "aliases": ["L1 IT Support Agent", "SOP Governance Hub", "Multi-Agent IT Automation"],
            "summary": (
                "Elverve internship work: enterprise L1 IT support automation splitting SOP governance "
                "from runtime execution. Includes a 6-agent ingestion/verification pipeline with msg/1.0 "
                "typed routing, RBAC + dual-custody sign-off, HMAC-SHA256 playbook signing, Shannon-entropy DLP, "
                "and a LangGraph orchestration hub with an LLM-free deterministic execution node, AST command "
                "sandbox, plan-hash-bound HITL approval, WinRM/SSH dispatch, and Qdrant hybrid RAG."
            ),
            "maturity": "elverve_internal_tested",
            "attributes": {
                "id": "elverve_l1_support_agent",
                "name": "Enterprise Multi-Agent L1 IT Support & SOP Governance Platform",
                "category": "Elverve Industry Work · Agentic AI",
                "status": "Elverve Internal Work · Developed & Tested",
                "github_url": None,
                "live_url": None,
                "tech_stack": [
                    "LangGraph", "Python", "Qdrant", "Groq", "Gemini", "NVIDIA NIM",
                    "WinRM", "SSH", "SQLite WAL", "HMAC-SHA256"
                ],
                "highlights": [
                    "Separated probabilistic planning/validation from an LLM-free deterministic Execution Agent.",
                    "Hardened command safety after red-teaming 14/20 regex sandbox bypasses and multi-pass variable-resolution escapes.",
                    "Built hybrid BM25 + dense RRF retrieval with parent-child chunking and cross-encoder reranking.",
                ],
            },
            "skills": ["skill:python", "skill:langgraph", "skill:qdrant", "skill:groq", "skill:agent_security"],
            "concepts": ["concept:bounded_autonomy", "concept:ast_sandboxing"],
        },
        {
            "node_id": "proj:hospital_voice_ai",
            "title": "Hospital Voice AI Assistant",
            "aliases": ["Hospital Voice AI", "Voice Receptionist", "Appointment Voice Assistant"],
            "summary": (
                "Elverve client work (developed & tested; not deployed to live clinic production): "
                "real-time speech-to-speech healthcare receptionist handling appointment booking, "
                "rescheduling, cancellation, and lookups over web WebSockets and Exotel telephony, "
                "using Gemini Live, Pipecat, Deepgram Nova-3, Cartesia, FastAPI, MySQL, and FSM workflows."
            ),
            "maturity": "elverve_client_developed_tested",
            "attributes": {
                "id": "hospital_voice_ai",
                "name": "Hospital Voice AI Assistant",
                "category": "Elverve Client Work · Voice AI",
                "status": "Elverve Client Work · Developed & Tested (Not in Production)",
                "github_url": None,
                "live_url": None,
                "tech_stack": [
                    "Gemini Live", "Pipecat", "FastAPI", "WebSockets",
                    "Exotel", "Deepgram", "Cartesia", "MySQL", "SQLAlchemy"
                ],
                "highlights": [
                    "Solved Gemini Live 1007 errors during tool/audio overlap using native ContextWindowCompression.",
                    "Eliminated phantom turns by packing compact [S]{...} state snapshots onto existing user turns.",
                    "Added session-level slot deduplication caches and Finite State Machine guards for reliable booking.",
                ],
            },
            "skills": ["skill:python", "skill:fastapi", "skill:pipecat", "skill:gemini_live", "skill:deepgram", "skill:mysql"],
            "concepts": ["concept:context_hygiene", "concept:bounded_autonomy"],
        },
        {
            "node_id": "proj:ai_voice_screening",
            "title": "Outbound AI Candidate Voice Screening Platform",
            "aliases": ["AI Voice Screening", "Phone Screener", "LiveKit Screening Agent"],
            "summary": (
                "Elverve industry work in active development: automated first-round India telephony "
                "screening (en-IN, hi-IN, regional code-mixing) built on LiveKit Agents, Plivo Zentrunk SIP, "
                "Sarvam saaras:v3-realtime STT & bulbul:v3 TTS, PostgreSQL FOR UPDATE SKIP LOCKED worker claims, "
                "Redis, and Next.js 16 dashboard."
            ),
            "maturity": "elverve_in_development",
            "attributes": {
                "id": "ai_voice_screening",
                "name": "Outbound AI Candidate Voice Screening Platform",
                "category": "Elverve Industry Work · Telephony Voice AI",
                "status": "Elverve Industry Work · In Active Build",
                "github_url": None,
                "live_url": None,
                "tech_stack": [
                    "LiveKit Agents", "Plivo SIP", "Sarvam AI", "Python",
                    "PostgreSQL", "Redis", "Next.js", "React"
                ],
                "highlights": [
                    "Implemented FOR UPDATE SKIP LOCKED + advisory transaction locks for concurrent call dispatch.",
                    "Enforced timezone-aware Asia/Kolkata calling windows with deterministic now_utc() injection.",
                    "Used PostgreSQL as the strict integration boundary across dialer workers, voice agent, and dashboard.",
                ],
            },
            "skills": ["skill:python", "skill:livekit", "skill:postgresql", "skill:nextjs"],
            "concepts": ["concept:bounded_autonomy"],
        },
        {
            "node_id": "proj:zerokey",
            "title": "ZeroKey (Browser-to-OpenAI API Gateway)",
            "aliases": ["ZeroKey", "Chat2API", "Cyberpradeep/ZeroKey"],
            "summary": (
                "Open-source experimental gateway (18 GitHub stars) converting authenticated web chat UIs "
                "into a local OpenAI-compatible /v1/chat/completions server via Playwright persistent browser "
                "profiles, supporting system prompts, multi-turn JSON tool calling, Think mode, and file uploads."
            ),
            "maturity": "experimental",
            "attributes": {
                "id": "zerokey",
                "name": "ZeroKey",
                "category": "Open Source · LLM Infrastructure",
                "status": "Open Source · 18 Stars on GitHub",
                "github_url": "https://github.com/Cyberpradeep/ZeroKey",
                "live_url": None,
                "stars": 18,
                "tech_stack": ["Python", "FastAPI", "Playwright", "structlog", "OpenAI API Spec"],
                "highlights": [
                    "Clean BaseProvider abstraction translating OpenAI chat completions and tool definitions into browser interactions.",
                    "Verified multi-turn function calling end-to-end with an automated booking agent harness.",
                ],
            },
            "skills": ["skill:python", "skill:fastapi", "skill:playwright"],
            "concepts": ["concept:bounded_autonomy"],
        },
        {
            "node_id": "proj:proteus",
            "title": "PROTEUS — API Evolution & Automated Repair",
            "aliases": ["PROTEUS", "Final Year Capstone", "API Evolution Monitoring"],
            "summary": (
                "Final-year B.E. capstone system addressing silent breaking changes and deprecations in "
                "third-party SDKs/APIs consumed by repositories. Combines dynamic API inventorying, immutable "
                "SHA-256 contract snapshots, append-only change detection, and uncertainty-preserving repair workflows."
            ),
            "maturity": "academic_experimental",
            "attributes": {
                "id": "proteus",
                "name": "PROTEUS",
                "category": "Final-Year Capstone · Developer Tooling",
                "status": "Active Capstone Build (Milestones A & B)",
                "github_url": "https://github.com/Cyberpradeep/proteus",
                "live_url": None,
                "tech_stack": ["Python", "uv", "Pydantic v2", "SQLite", "pytest", "mypy", "Ruff"],
                "highlights": [
                    "Replaced brittle static provider lists with dynamic repository AST/import inventory scanning.",
                    "Preserves explicit uncertainty contracts (UNKNOWN, UNAVAILABLE, CANNOT_SAFELY_DETERMINE) rather than guessing.",
                ],
            },
            "skills": ["skill:python", "skill:sqlite"],
            "concepts": ["concept:sandbox_first_dev"],
        },
        {
            "node_id": "proj:agent_skills",
            "title": "Agent-Skills (agent-eval-tracer & isolate-verify-integrate)",
            "aliases": ["Agent-Skills", "agent-eval-tracer", "isolate-verify-integrate"],
            "summary": (
                "Published skill suite for coding and multi-agent engineering: agent-eval-tracer targets the "
                "'masking' failure mode where end-to-end pass rates hide broken subagents; isolate-verify-integrate "
                "enforces git-worktree sandbox execution and human sign-off before touching main code."
            ),
            "maturity": "deployed",
            "attributes": {
                "id": "agent_skills",
                "name": "Agent-Skills",
                "category": "Open Source · Agent Evaluation & Safety",
                "status": "Published on GitHub",
                "github_url": "https://github.com/Cyberpradeep/Agent-Skills",
                "live_url": None,
                "tech_stack": ["Python", "Git Worktrees", "Multi-Agent Evaluation", "Agent Skills"],
                "highlights": [
                    "Layer-isolated agent evaluation with planted-fact memory retention tests and determinism checks.",
                    "Risk-tiered sandbox verification keeping real dependencies read-only without fragile mocks.",
                ],
            },
            "skills": ["skill:python", "skill:agent_eval", "skill:git"],
            "concepts": ["concept:layer_isolated_eval", "concept:sandbox_first_dev"],
        },
        {
            "node_id": "proj:english_tutor",
            "title": "AI English Tutor Companion",
            "aliases": ["English Tutor", "AI_English_Tutor_Conversational_AI", "VRM Tutor"],
            "summary": (
                "Real-time spoken English practice companion featuring Tutor, Mentor, and Companion modes "
                "with a Three.js VRM 3D avatar, procedural blinking, emotion state machine, and Gemini Live "
                "speech-to-speech orchestration deployed on Railway."
            ),
            "maturity": "deployed",
            "attributes": {
                "id": "english_tutor",
                "name": "AI English Tutor Companion",
                "category": "Voice AI & 3D Web",
                "status": "Deployed (Railway)",
                "github_url": "https://github.com/Cyberpradeep/AI_English_Tutor_Conversational_AI",
                "live_url": None,
                "tech_stack": ["Gemini Live", "Pipecat", "FastAPI", "Three.js", "VRM", "Railway"],
                "highlights": [
                    "Real-time audio-amplitude lip-sync and mood-driven VRM character expressions.",
                    "Low-latency VAD barge-in handling for natural conversational practice.",
                ],
            },
            "skills": ["skill:python", "skill:fastapi", "skill:pipecat", "skill:gemini_live", "skill:threejs"],
            "concepts": ["concept:context_hygiene"],
        },
        {
            "node_id": "proj:monospend",
            "title": "MonoSpend — Minimalist Cash & UPI Expense Tracker",
            "aliases": ["MonoSpend", "expense-tracking"],
            "summary": (
                "Deployed personal daily expense tracker tailored to Indian cash-on-hand versus bank balance "
                "accounting across GPay, PhonePe, Paytm, CRED, Amazon Pay, BHIM, and Navi UPI, built with Flask, "
                "Vanilla JS, and Supabase on Vercel."
            ),
            "maturity": "deployed",
            "attributes": {
                "id": "monospend",
                "name": "MonoSpend",
                "category": "Full-Stack Web · Deployed",
                "status": "Deployed (Vercel)",
                "github_url": "https://github.com/Cyberpradeep/expense-tracking",
                "live_url": "https://mono-spend.vercel.app",
                "tech_stack": ["Python", "Flask", "Vanilla JS", "Supabase", "Vercel"],
                "highlights": [
                    "Clean editorial monochrome layout with strict separation of liquid cash and UPI/bank flows.",
                    "Debugged Vercel serverless WSGI initialization and environment variable edge cases.",
                ],
            },
            "skills": ["skill:python", "skill:javascript", "skill:postgresql"],
            "concepts": [],
        },
        {
            "node_id": "proj:cactus_asset_agent",
            "title": "Cactus Visual Asset Selection Agent",
            "aliases": ["Cactus", "Image Scout", "Cactus Visual Asset Agent"],
            "summary": (
                "Experimental multimodal asset-curation pipeline for automated video creation: DuckDuckGo discovery, "
                "SSRF-safe ingestion, SHA-256 + 64-bit dHash deduplication, VLM constraint verification, "
                "content-addressable storage, SQLite WAL outbox, and Neo4j Knowledge Graph (87/87 pytest passing)."
            ),
            "maturity": "experimental",
            "attributes": {
                "id": "cactus_asset_agent",
                "name": "Cactus Visual Asset Selection Agent",
                "category": "Multimodal AI & Knowledge Graphs",
                "status": "Experimental · 87/87 Tests Passing",
                "github_url": None,
                "live_url": None,
                "tech_stack": ["Python", "Neo4j", "SQLite WAL", "FastMCP", "Streamlit", "VLM"],
                "highlights": [
                    "Achieved 0.0% hard-constraint escape rate across watermark, resolution, and aspect checks.",
                    "Isolated external Neo4j AuraDB outages cleanly using a transactional SQLite outbox.",
                ],
            },
            "skills": ["skill:python", "skill:sqlite", "skill:mcp"],
            "concepts": ["concept:bounded_autonomy"],
        },
        {
            "node_id": "proj:webflow_engine",
            "title": "WebFlow Semantic Browser Automation Engine",
            "aliases": ["WebFlow Engine", "msp-fin"],
            "summary": (
                "Experimental 'Demonstrate Once, Automate Repeatedly' TypeScript/Playwright monorepo bridging "
                "brittle CSS selectors and expensive per-step LLM browser agents via 5-tier semantic locators "
                "and parameter/secret firewalls."
            ),
            "maturity": "experimental",
            "attributes": {
                "id": "webflow_engine",
                "name": "WebFlow Semantic Browser Automation Engine",
                "category": "Browser Automation",
                "status": "Experimental",
                "github_url": None,
                "live_url": None,
                "tech_stack": ["TypeScript", "Playwright", "SQLite", "SSE"],
                "highlights": [
                    "5-tier semantic locator fallback chain prioritizing accessibility roles and labels.",
                    "Avoids fragile coordinate clicking and keeps sensitive credentials out of LLM prompts.",
                ],
            },
            "skills": ["skill:javascript", "skill:playwright", "skill:sqlite"],
            "concepts": ["concept:bounded_autonomy"],
        },
        {
            "node_id": "proj:genai_coach",
            "title": "GenAI Coach Chatbot",
            "aliases": ["GenAI_Coaach_ChatBot", "GenAI Coach"],
            "summary": (
                "Multi-provider RAG learning chatbot combining Flask, LiteLLM provider abstraction, local "
                "Ollama models, ChromaDB vector retrieval, DuckDuckGo search, and MySQL persistence."
            ),
            "maturity": "learning",
            "attributes": {
                "id": "genai_coach",
                "name": "GenAI Coach Chatbot",
                "category": "Applied AI · Learning Build",
                "status": "Learning Project",
                "github_url": "https://github.com/Cyberpradeep/GenAI_Coaach_ChatBot",
                "live_url": None,
                "tech_stack": ["Python", "Flask", "LiteLLM", "Ollama", "ChromaDB", "MySQL"],
                "highlights": [
                    "Unified cloud and local Ollama inference behind LiteLLM.",
                ],
            },
            "skills": ["skill:python", "skill:mysql"],
            "concepts": [],
        },
        {
            "node_id": "proj:pizzabot_foundry",
            "title": "PizzaBot — Azure AI Foundry Agent",
            "aliases": ["pizza-agent-azure-foundry", "PizzaBot"],
            "summary": (
                "Hands-on agent exploration built with Microsoft Azure AI Foundry SDK and Python alongside "
                "Microsoft Certified AI-103 preparation."
            ),
            "maturity": "learning",
            "attributes": {
                "id": "pizzabot_foundry",
                "name": "PizzaBot (Azure AI Foundry)",
                "category": "Cloud AI · Learning Build",
                "status": "Learning Project",
                "github_url": "https://github.com/Cyberpradeep/pizza-agent-azure-foundry",
                "live_url": None,
                "tech_stack": ["Python", "Azure AI Foundry SDK"],
                "highlights": ["Connected Azure AI-103 coursework to SDK-based agent workflows."],
            },
            "skills": ["skill:python", "skill:azure_ai"],
            "concepts": [],
        },
        {
            "node_id": "proj:email_spam_ml",
            "title": "Email Spam Detection System",
            "aliases": ["Email Spam Detection", "Spam Classifier"],
            "summary": (
                "Edunet Foundation internship ML project classifying spam vs ham emails using TF-IDF and "
                "Scikit-learn classification models."
            ),
            "maturity": "completed",
            "attributes": {
                "id": "email_spam_ml",
                "name": "Email Spam Detection System",
                "category": "Machine Learning",
                "status": "Completed (Edunet Internship)",
                "github_url": None,
                "live_url": None,
                "tech_stack": ["Python", "Scikit-learn", "TF-IDF"],
                "highlights": ["Precision-focused evaluation pipeline for text classification."],
            },
            "skills": ["skill:python", "skill:scikit_learn"],
            "concepts": [],
        },
        {
            "node_id": "proj:canteen_preorder",
            "title": "Canteen Preorder Web Application",
            "aliases": ["Canteen Preorder"],
            "summary": "Academic web application built to streamline campus canteen pre-orders and queue timing.",
            "maturity": "academic",
            "attributes": {
                "id": "canteen_preorder",
                "name": "Canteen Preorder Web Application",
                "category": "Academic Web App",
                "status": "Academic Project",
                "github_url": None,
                "live_url": None,
                "tech_stack": ["Python", "JavaScript", "SQL"],
                "highlights": ["Reduced order friction through structured menu/slot scheduling."],
            },
            "skills": ["skill:python", "skill:javascript"],
            "concepts": [],
        },
    ]

    # 4. Skills (4 Quadrants matching the editorial GenUI grid)
    skills = [
        ("skill:langgraph", "LangGraph & Multi-Agent Orchestration", "Agentic & LLM Systems", ["LangGraph", "State Machines"]),
        ("skill:mcp", "Model Context Protocol (MCP) & Tool Calling", "Agentic & LLM Systems", ["MCP", "FastMCP", "Function Calling"]),
        ("skill:agent_eval", "Agent Evaluation & Isolated Tracing", "Agentic & LLM Systems", ["agent-eval-tracer", "LangSmith", "Laminar"]),
        ("skill:qdrant", "Hybrid RAG (Qdrant, BM25 + RRF, FTS5)", "Agentic & LLM Systems", ["Qdrant", "ChromaDB", "SQLite FTS5"]),
        ("skill:groq", "Groq / LiteLLM / Ollama Model Routing", "Agentic & LLM Systems", ["Groq", "LiteLLM", "Ollama"]),

        ("skill:gemini_live", "Google Gemini Live Multimodal API", "Voice & Real-Time AI", ["Gemini Live", "ContextWindowCompression"]),
        ("skill:pipecat", "Pipecat Voice Orchestration", "Voice & Real-Time AI", ["Pipecat", "VAD", "Barge-In"]),
        ("skill:livekit", "LiveKit Agents & SIP Telephony", "Voice & Real-Time AI", ["LiveKit", "Plivo", "Exotel"]),
        ("skill:deepgram", "Real-Time STT & TTS (Deepgram, Sarvam, Cartesia)", "Voice & Real-Time AI", ["Deepgram Nova-3", "Sarvam AI", "Cartesia"]),

        ("skill:fastapi", "FastAPI, WebSockets & Server-Sent Events", "Backend, Infra & Security", ["FastAPI", "WebSockets", "SSE"]),
        ("skill:postgresql", "PostgreSQL, MySQL & SQLite WAL", "Backend, Infra & Security", ["PostgreSQL", "MySQL", "SQLAlchemy", "SQLite"]),
        ("skill:sqlite", "SQLite WAL & Knowledge Graphs", "Backend, Infra & Security", ["SQLite", "Neo4j"]),
        ("skill:docker", "Docker, Caddy & Oracle Cloud Linux", "Backend, Infra & Security", ["Docker", "Caddy", "Ubuntu", "OCI"]),
        ("skill:agent_security", "AST Command Sandboxing, RBAC & HMAC Signing", "Backend, Infra & Security", ["Sandboxing", "OWASP Agentic", "HMAC"]),
        ("skill:playwright", "Playwright Browser Automation", "Backend, Infra & Security", ["Playwright"]),
        ("skill:azure_ai", "Microsoft Azure AI Foundry (AI-103)", "Backend, Infra & Security", ["Azure AI Foundry"]),
        ("skill:git", "Git & Git-Worktree Sandboxing", "Backend, Infra & Security", ["Git"]),

        ("skill:python", "Python (AsyncIO, Pydantic v2, pytest)", "Languages & Applied ML", ["Python"]),
        ("skill:java", "Java (DSA & Core Foundations)", "Languages & Applied ML", ["Java"]),
        ("skill:javascript", "JavaScript / TypeScript / Next.js", "Languages & Applied ML", ["JavaScript", "TypeScript", "Next.js"]),
        ("skill:threejs", "Three.js, WebGL & VRM 3D Avatars", "Languages & Applied ML", ["Three.js", "VRM"]),
        ("skill:scikit_learn", "Scikit-learn, TensorFlow & Applied ML", "Languages & Applied ML", ["Scikit-learn", "TensorFlow"]),
    ]

    for sid, title, quadrant, aliases in skills:
        put_node(
            node_id=sid,
            node_type="Skill",
            title=title,
            summary=f"{title} ({quadrant})",
            aliases=aliases,
            attributes={"quadrant": quadrant, "name": title},
            visibility="public",
            maturity="verified",
            source="reconciled_profile",
        )

    # 5. Engineering Philosophy / Concepts
    concepts = [
        (
            "concept:bounded_autonomy",
            "Bounded Autonomy & Deterministic Execution",
            "Keep LLMs focused on intent parsing and structured planning, while LLM-free execution nodes, "
            "Finite State Machines, and schema validators handle side effects.",
            ["Bounded Autonomy", "Deterministic Execution", "FSM Orchestration"],
        ),
        (
            "concept:layer_isolated_eval",
            "Layer-Isolated Multi-Agent Evaluation",
            "End-to-end pass rates mask failing intermediate agents; each planning, retrieval, and execution "
            "layer must be traced and evaluated in isolation.",
            ["Layer-Isolated Eval", "Masking Failure"],
        ),
        (
            "concept:context_hygiene",
            "Dual-Track Voice/Text Context Hygiene",
            "Keep real-time Voice Live sessions and typed Text sessions synchronized via one canonical store "
            "using compact state deltas and native context compression.",
            ["Context Hygiene", "Split-Brain Prevention"],
        ),
        (
            "concept:ast_sandboxing",
            "AST Command Sandboxing & Cryptographic Plan Approval",
            "Regex command allowlists are easily bypassed; execution planes require AST parsing, multi-pass "
            "variable resolution checks, and plan-hash-bound human approval.",
            ["AST Sandboxing", "Plan-Hash HITL"],
        ),
        (
            "concept:sandbox_first_dev",
            "Sandbox-First Isolate-Verify-Integrate Workflow",
            "AI coding agents should prototype and verify changes in isolated git worktrees against real "
            "dependencies before merging into production code.",
            ["Isolate Verify Integrate", "Sandbox-First"],
        ),
    ]
    for cid, title, summary, aliases in concepts:
        put_node(
            node_id=cid,
            node_type="Concept",
            title=title,
            summary=summary,
            aliases=aliases,
            attributes={"title": title, "thesis": summary},
            visibility="public",
            maturity="verified",
            source="reconciled_profile",
        )

    for proj in projects:
        put_node(
            node_id=proj["node_id"],
            node_type="Project",
            title=proj["title"],
            summary=proj["summary"],
            aliases=proj["aliases"],
            attributes=proj["attributes"],
            visibility="public",
            maturity=proj["maturity"],
            source="reconciled_profile",
        )
        link("person:pradeep_selladurai", "BUILT", proj["node_id"])
        for sid in proj.get("skills", []):
            link(proj["node_id"], "USES", sid)
        for cid in proj.get("concepts", []):
            link(proj["node_id"], "DEMONSTRATES", cid)

    # 6. Verified Open-Source Pull Requests (exact status verified Dec 30, 2026)
    prs = [
        ("pr:perplexity_ai_111", "helallao/perplexity-ai #111", "merged", "https://github.com/helallao/perplexity-ai/pull/111", "perplexity-ai"),
        ("pr:perplexity_ai_116", "helallao/perplexity-ai #116", "merged", "https://github.com/helallao/perplexity-ai/pull/116", "perplexity-ai"),
        ("pr:perplexity_ai_117", "helallao/perplexity-ai #117", "merged", "https://github.com/helallao/perplexity-ai/pull/117", "perplexity-ai"),
        ("pr:openhands_20009", "OpenHands/OpenHands #20009", "open", "https://github.com/OpenHands/OpenHands/pull/20009", "OpenHands"),
        ("pr:openhands_20545", "OpenHands/OpenHands #20545", "open", "https://github.com/OpenHands/OpenHands/pull/20545", "OpenHands"),
        ("pr:harness2_159", "google-research/harness2 #159 (Windows compatibility fix)", "open", "https://github.com/google-research/harness2/pull/159", "harness2"),
        ("pr:harness2_160", "google-research/harness2 #160 (--bench local support)", "open", "https://github.com/google-research/harness2/pull/160", "harness2"),
        ("pr:harness2_205", "google-research/harness2 #205", "open", "https://github.com/google-research/harness2/pull/205", "harness2"),
        ("pr:awesome_agent_skills_432", "VoltAgent/awesome-agent-skills #432", "merged", "https://github.com/VoltAgent/awesome-agent-skills/pull/432", "awesome-agent-skills"),
    ]
    for pr_id, title, state, url, repo_short in prs:
        put_node(
            node_id=pr_id,
            node_type="OpenSourcePR",
            title=title,
            summary=f"Pull request {title} — current status: {state}.",
            aliases=[title, repo_short, f"PR #{pr_id.rsplit('_', 1)[-1]}"],
            attributes={"repo": repo_short, "state": state, "url": url, "verified_date": "2026-12-30"},
            visibility="public",
            maturity="verified",
            source="github_verified",
        )
        link("person:pradeep_selladurai", "CONTRIBUTED_TO", pr_id)

    # 7. Certifications (preserve existing visual assets + verify links from certifications.json)
    cert_raw = _load_json("certifications.json")
    cert_list = cert_raw.get("completed_certifications", []) if isinstance(cert_raw, dict) else []
    for idx, cert in enumerate(cert_list):
        code = (cert.get("code") or "").strip().lower().replace("-", "_")
        cid = cert.get("id") or code or f"cert_{idx}"
        node_id = f"cert:{cid}_{idx}" if not cert.get("id") else f"cert:{cid}"
        title = cert.get("name") or cert.get("title") or cid
        issuer = cert.get("provider") or cert.get("issuer") or ""
        date_str = cert.get("earned_date") or cert.get("date") or ""
        put_node(
            node_id=node_id,
            node_type="Certification",
            title=title,
            summary=f"{title} issued by {issuer} ({date_str}).",
            aliases=[a for a in (title, issuer, cert.get("code", ""), cid) if a],
            attributes=cert,
            visibility="public",
            maturity="verified",
            source="certifications_json",
        )
        link("person:pradeep_selladurai", "EARNED", node_id)

    # 8. Achievements & Public Log Entries
    ach_raw = _load_json("achievements.json")
    ach_highlights = (
        ach_raw.get("achievement_summary", {}).get("highlights", [])
        if isinstance(ach_raw, dict)
        else []
    )
    for idx, hl in enumerate(ach_highlights):
        title = str(hl).strip()
        if not title:
            continue
        put_node(
            node_id=f"log:ach_{idx}",
            node_type="LogEntry",
            title=title,
            summary=f"Verified portfolio achievement: {title}.",
            aliases=[title],
            attributes={"highlight": title},
            visibility="public",
            maturity="verified",
            source="achievements_json",
        )
        link("person:pradeep_selladurai", "ACHIEVED", f"log:ach_{idx}")

    extra_logs = [
        (
            "log:msme_ideathon",
            "MSME Ideathon 5.0 Finalist",
            "Selected as finalist / next-round contender in MSME Ideathon 5.0.",
            {"category": "Competition", "year": "2025"},
        ),
        (
            "log:oci_portfolio_live",
            "Deployed 3D Agentic Portfolio Live on Oracle Cloud Always Free",
            "Shipped portfolio_agentic Stage 1 live on OCI E2.1.Micro with Docker, Caddy auto-HTTPS, and DuckDNS.",
            {"category": "Milestone", "date": "2026-12-20", "url": "https://pradeep-twin.duckdns.org"},
        ),
    ]
    for lid, title, summary, attrs in extra_logs:
        put_node(
            node_id=lid,
            node_type="LogEntry",
            title=title,
            summary=summary,
            aliases=[title],
            attributes=attrs,
            visibility="public",
            maturity="verified",
            source="reconciled_profile",
        )
        link("person:pradeep_selladurai", "LOGGED", lid)

    # 9. Private Owner-Only Memory Nodes (NEVER visible in public scope)
    private_nodes = [
        (
            "mem:communication_and_learning_style",
            "MemoryFact",
            "Owner Communication & Learning Preferences",
            (
                "Pradeep prefers direct, mechanism-first explanations without fluff or buzzwords. "
                "Uses Tanglish casually. Keeps Java specifically for DSA practice while refusing "
                "generic MERN-stack positioning. Prefers testing against real logs and running multi-perspective "
                "audits before coding."
            ),
            {"tags": ["style", "tanglish", "java-dsa", "anti-slop"]},
        ),
        (
            "mem:local_dev_environment",
            "MemoryFact",
            "Owner Local Hardware & Free-Tier Constraints",
            (
                "Runs Windows 11 (Core i5-8365U, 16 GB RAM, Intel UHD 620, tight C: drive, workspaces on D:). "
                "Prefers lightweight Python/SQLite tooling locally and zero-card cloud free tiers "
                "(Oracle Cloud Always Free, Hugging Face, Vercel, Groq, Z.ai, NVIDIA NIM)."
            ),
            {"tags": ["hardware", "windows", "free-tier"]},
        ),
        (
            "mem:career_focus_2027",
            "MemoryFact",
            "Active 2027 Career Positioning",
            (
                "Graduating 2027 (CGPA 8.4). Targeting AI Engineer, Agentic AI Engineer, Voice AI, and "
                "Forward Deployed Engineer (FDE) roles. Writing mechanism-first technical posts on "
                "LinkedIn, Medium, X, and Reddit; runs the 'End With LLM' YouTube channel."
            ),
            {"tags": ["career", "fde", "youtube"]},
        ),
    ]
    for nid, ntype, title, summary, attrs in private_nodes:
        put_node(
            node_id=nid,
            node_type=ntype,
            title=title,
            summary=summary,
            aliases=[title],
            attributes=attrs,
            visibility="private",
            maturity="verified",
            source="owner_private",
        )
        link("person:pradeep_selladurai", "PREFERS", nid)

    store.set_sync_state("last_seeded_at", "2026-12-20T00:00:00Z")
    return {"seeded_nodes": nodes_added, "seeded_edges": edges_added, "already_populated": 0}
