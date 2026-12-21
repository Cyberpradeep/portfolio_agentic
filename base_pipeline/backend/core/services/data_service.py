"""
Data Service: In-memory cached portfolio knowledge base loader and query resolver.
Loads structured JSON files once on startup to eliminate repetitive disk I/O in async loops.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional
from config import DATA_DIR
from core.okf.store import okf_store

# In-memory storage for JSON datasets (fallback & certification/FAQ static enrichment)
_CACHE: Dict[str, Any] = {}


def _okf_ready() -> bool:
    try:
        return okf_store.count_nodes("public") > 0
    except Exception:
        return False


def query_okf_public(query: str, hops: int = 1, limit: int = 5) -> Dict[str, Any]:
    """Query public-scope OKF nodes & 1-2 hop graph neighborhood safely."""
    if not _okf_ready():
        return {"query": query, "scope": "public", "matched_nodes": [], "related_nodes": [], "edges": [], "retrieved_ids": []}
    return okf_store.query_knowledge(query, scope="public", hops=hops, limit=limit)


def _load(filename: str) -> Any:
    if filename not in _CACHE:
        file_path = DATA_DIR / filename
        if not file_path.exists():
            return {}
        with open(file_path, "r", encoding="utf-8") as f:
            _CACHE[filename] = json.load(f)
    return _CACHE[filename]


def preload_all_data():
    """Warm up in-memory cache on application startup."""
    filenames = [
        "about.json",
        "projects.json",
        "skills.json",
        "certifications.json",
        "experience.json",
        "achievements.json",
        "portfolio_faqs.json"
    ]
    for fn in filenames:
        _load(fn)
    print(f"[DATA_SERVICE] Preloaded {len(_CACHE)} knowledge datasets into memory.")


def get_about_data() -> dict:
    base = dict(_load("about.json") or {})
    if _okf_ready():
        person = okf_store.get_node("person:pradeep_selladurai", scope="public")
        if person:
            attrs = person.get("attributes") or {}
            edu = attrs.get("education") or {}
            base.update({
                "name": attrs.get("name", base.get("name", "Pradeep Selladurai")),
                "title": attrs.get("title", base.get("title", "")),
                "tagline": attrs.get("tagline", base.get("tagline", "")),
                "summary": person.get("summary", base.get("summary", "")),
                "location": attrs.get("location", base.get("location", "")),
                "email": attrs.get("email", base.get("email", "")),
                "github": attrs.get("github", base.get("github", "")),
                "linkedin": attrs.get("linkedin", base.get("linkedin", "")),
                "portfolio_url": attrs.get("portfolio_url", "https://pradeep-twin.duckdns.org"),
                "cgpa": edu.get("cgpa", "8.4"),
                "hsc_percentage": edu.get("hsc_percentage", "87%"),
                "graduation_year": edu.get("graduation_year", 2027),
                "education": edu or base.get("education", {}),
                "target_roles": attrs.get("target_roles", []),
                "okf_id": person["id"],
            })
    return base


def _okf_project_to_dict(node: Dict[str, Any]) -> Dict[str, Any]:
    attrs = node.get("attributes") or {}
    techs = attrs.get("tech_stack") or attrs.get("technologies") or []
    return {
        "id": attrs.get("id") or node["id"].replace("proj:", ""),
        "okf_id": node["id"],
        "name": attrs.get("name") or node["title"],
        "type": attrs.get("category") or attrs.get("status") or "Project",
        "status": attrs.get("status") or node.get("maturity") or "",
        "maturity": node.get("maturity") or "",
        "summary": node.get("summary", ""),
        "technologies": techs,
        "features": attrs.get("highlights") or [],
        "highlights": attrs.get("highlights") or [],
        "github_url": attrs.get("github_url"),
        "live_url": attrs.get("live_url"),
        "aliases": node.get("aliases") or [],
    }


def get_projects_data() -> dict:
    if _okf_ready():
        nodes = okf_store.list_nodes(node_type="Project", scope="public", limit=50)
        if nodes:
            priority_order = {
                "proj:portfolio_agentic": 0,
                "proj:elverve_l1_support_agent": 1,
                "proj:hospital_voice_ai": 2,
                "proj:ai_voice_screening": 3,
                "proj:zerokey": 4,
                "proj:proteus": 5,
                "proj:agent_skills": 6,
                "proj:english_tutor": 7,
                "proj:monospend": 8,
                "proj:cactus_asset_agent": 9,
                "proj:webflow_engine": 10,
                "proj:genai_coach": 11,
                "proj:pizzabot_foundry": 12,
                "proj:email_spam_ml": 13,
                "proj:canteen_preorder": 14,
            }
            nodes_sorted = sorted(nodes, key=lambda n: (priority_order.get(n["id"], 99), n["title"]))
            return {"projects": [_okf_project_to_dict(n) for n in nodes_sorted]}
    return _load("projects.json")


def get_skills_data() -> dict:
    return _load("skills.json")


_SKILL_DISPLAY_NAMES = {
    "python": "Python",
    "java": "Java",
    "javascript": "JavaScript",
    "html": "HTML",
    "css": "CSS",
    "bootstrap": "Bootstrap",
    "threejs": "Three.js",
    "fastapi": "FastAPI",
    "flask": "Flask",
    "websockets": "WebSockets",
    "sqlalchemy": "SQLAlchemy",
    "mysql": "MySQL",
    "sqlite": "SQLite",
    "mongodb": "MongoDB",
    "supabase": "Supabase",
    "azure": "Azure AI",
    "railway": "Railway",
    "huggingface": "HuggingFace",
    "gemini": "Gemini",
    "gemini_live": "Gemini Live",
    "litellm": "LiteLLM",
    "ollama": "Ollama",
    "openrouter": "OpenRouter",
    "grok_sdk": "Groq / Grok SDK",
    "openai_realtime": "OpenAI Realtime",
    "personaplex": "Personaplex",
    "crewai": "CrewAI",
    "microsoft_agent_framework": "MS Agent Framework",
    "pipecat": "Pipecat",
    "rag": "RAG",
    "vectorless_retrieval": "Vectorless Retrieval",
    "tool_calling": "Tool Calling",
    "function_calling": "Function Calling",
    "multi_agent_systems": "Multi-Agent Systems",
    "agent_orchestration": "Agent Orchestration",
    "context_management": "Context Management",
    "context_summarization": "Context Summarization",
    "context_slicing": "Context Slicing",
    "token_optimization": "Token Optimization",
    "fsm_orchestration": "FSM Orchestration",
    "stateless_agent_architecture": "Stateless Agents",
    "latency_reduction": "Latency Optimization",
}


def _format_skill_keys(section: Any, limit: int = 8) -> List[str]:
    if not isinstance(section, dict):
        return []
    out: List[str] = []
    for key, val in section.items():
        if key in ("real_world_usage", "projects", "experience", "background"):
            continue
        if val is False:
            continue
        label = _SKILL_DISPLAY_NAMES.get(key, key.replace("_", " ").title())
        if label not in out:
            out.append(label)
        if len(out) >= limit:
            break
    return out


def get_skill_quadrants() -> List[Dict[str, Any]]:
    """Build 4-quadrant UI skill taxonomy from public OKF Skill nodes, falling back to skills.json."""
    if _okf_ready():
        skill_nodes = okf_store.list_nodes(node_type="Skill", scope="public", limit=60)
        if skill_nodes:
            buckets: Dict[str, List[str]] = {
                "Agentic & LLM Systems": [],
                "Voice & Real-Time AI": [],
                "Backend, Infra & Security": [],
                "Languages & Applied ML": [],
            }
            for s in skill_nodes:
                attrs = s.get("attributes") or {}
                q_name = attrs.get("quadrant", "Languages & Applied ML")
                label = attrs.get("name") or s["title"]
                buckets.setdefault(q_name, [])
                if label not in buckets[q_name] and len(buckets[q_name]) < 8:
                    buckets[q_name].append(label)
            return [{"title": k, "items": v} for k, v in buckets.items() if v]

    skills = get_skills_data()

    lang_backend = (
        _format_skill_keys(skills.get("programming_languages"), 4)
        + _format_skill_keys(skills.get("backend"), 4)
        + _format_skill_keys(skills.get("databases"), 3)
    )
    frontend_tools = _format_skill_keys(skills.get("frontend"), 5) + ["Docker", "Git"]
    ai_agentic = (
        _format_skill_keys(skills.get("llm_platforms_and_models"), 4)
        + _format_skill_keys(skills.get("agent_frameworks"), 3)
        + _format_skill_keys(skills.get("ai_concepts"), 3)
    )
    concepts_cloud = (
        _format_skill_keys(skills.get("optimization_and_architecture"), 4)
        + _format_skill_keys(skills.get("context_engineering"), 3)
        + _format_skill_keys(skills.get("cloud_and_platforms"), 3)
    )

    def _dedupe(items: List[str], cap: int = 8) -> List[str]:
        seen = set()
        res = []
        for item in items:
            if item not in seen:
                seen.add(item)
                res.append(item)
                if len(res) >= cap:
                    break
        return res

    return [
        {"title": "Languages & Backend", "items": _dedupe(lang_backend, 8)},
        {"title": "Frontend & Tools", "items": _dedupe(frontend_tools, 7)},
        {"title": "AI & Agentic Systems", "items": _dedupe(ai_agentic, 8)},
        {"title": "Architecture & Cloud", "items": _dedupe(concepts_cloud, 8)},
    ]


def get_experience_data() -> dict:
    if _okf_ready():
        exp_nodes = okf_store.list_nodes(node_type="Experience", scope="public", limit=20)
        if exp_nodes:
            ordered = sorted(exp_nodes, key=lambda n: 0 if "elverve" in n["id"] else 1)
            experiences = []
            for n in ordered:
                attrs = n.get("attributes") or {}
                experiences.append({
                    "id": n["id"],
                    "role": attrs.get("role", n["title"]),
                    "company": attrs.get("company", ""),
                    "period": attrs.get("period", ""),
                    "type": attrs.get("type", ""),
                    "location": attrs.get("location", ""),
                    "description": n.get("summary", ""),
                    "summary": n.get("summary", ""),
                    "highlights": attrs.get("highlights", []),
                })
            return {"experiences": experiences, "professional_experience": experiences}
    return _load("experience.json")


def get_certifications_data() -> dict:
    return _load("certifications.json")


def get_achievements_data() -> dict:
    base = dict(_load("achievements.json") or {})
    if _okf_ready():
        prs = okf_store.list_nodes(node_type="OpenSourcePR", scope="public", limit=25)
        logs = okf_store.list_nodes(node_type="LogEntry", scope="public", limit=25)
        base["open_source_prs"] = [
            {
                "id": p["id"],
                "title": p["title"],
                "state": (p.get("attributes") or {}).get("state", "open"),
                "url": (p.get("attributes") or {}).get("url", ""),
                "repo": (p.get("attributes") or {}).get("repo", ""),
            }
            for p in prs
        ]
        base["milestones"] = [
            {
                "id": l["id"],
                "title": l["title"],
                "summary": l.get("summary", ""),
            }
            for l in logs
        ]
    return base


def get_faqs_data() -> dict:
    return _load("portfolio_faqs.json")


def find_project(project_name: str) -> Optional[dict]:
    """
    Finds project using exact name, alias, substring, or keyword intersection.
    """
    if not project_name or not str(project_name).strip():
        return None

    clean_query = str(project_name).strip().lower()
    data = get_projects_data()
    projects = data.get("projects", [])

    # 1. Exact, alias, or substring match
    for proj in projects:
        aliases = proj.get("aliases", [])
        p_name = proj.get("name", "").lower()
        p_id = proj.get("id", "").lower()
        if (
            clean_query in p_name
            or clean_query in p_id
            or any(clean_query in str(a).lower() for a in aliases)
            or any(str(a).lower() in clean_query for a in aliases)
        ):
            return proj

    # 2. Word-level fuzzy matching against name, id, and aliases
    query_words = set(clean_query.split())
    for proj in projects:
        aliases = proj.get("aliases", [])
        alias_words = []
        for a in aliases:
            alias_words.extend(str(a).lower().split())
        proj_words = set(proj.get("name", "").lower().split() + proj.get("id", "").lower().split() + alias_words)
        if len(query_words.intersection(proj_words)) >= 2 or any(qw in proj.get("name", "").lower() for qw in query_words if len(qw) > 4):
            return proj

    # 3. Fallback: match summary or category keywords
    for proj in projects:
        summary = proj.get("summary", "").lower()
        category = [c.lower() for c in proj.get("category", [])] if isinstance(proj.get("category"), list) else []
        if any(qw in summary for qw in query_words if len(qw) > 3) or any(qw in category for qw in query_words):
            return proj

    return None


def resolve_certification(query: str) -> Optional[dict]:
    """
    Matches certification name or keywords against verified credentials.
    """
    if not query or not str(query).strip():
        return None

    q = str(query).strip().lower()
    data = get_certifications_data()
    completed = data.get("completed_certifications", [])

    # Azure AI Apps and Agents Developer Associate (AI-103 / AI-102)
    if any(k in q for k in ["104", "103", "102", "associate", "agent", "apps and agent", "ai app", "azure ai agent"]):
        for c in completed:
            c_name = c.get("name", "").lower()
            if "apps and agents" in c_name or "ai-10" in c.get("code", "").lower() or "ai-10" in c_name:
                return c

    # Azure AI Fundamentals (AI-900)
    if any(k in q for k in ["900", "fundamental", "azure ai fundamental", "ai-900"]):
        for c in completed:
            if "fundamentals" in c.get("name", "").lower() and "azure" in c.get("name", "").lower():
                return c

    # GitHub Foundations (GH-900)
    if any(k in q for k in ["github", "gh-900", "git"]):
        for c in completed:
            if "github" in c.get("name", "").lower():
                return c

    # Distributed Systems
    if "distributed" in q:
        for c in completed:
            if "distributed" in c.get("name", "").lower():
                return c

    # Edge Computing
    if "edge" in q:
        for c in completed:
            if "edge" in c.get("name", "").lower():
                return c

    # EC-Council / Android Bug Bounty
    if any(k in q for k in ["bug bounty", "android", "rat", "ec-council"]):
        for c in completed:
            if "bug bounty" in c.get("name", "").lower() or "ec-council" in c.get("provider", "").lower():
                return c

    # Cisco
    if any(k in q for k in ["cisco", "network", "tcp"]):
        for c in completed:
            if "cisco" in c.get("provider", "").lower() or "network" in c.get("name", "").lower():
                return c

    # Cyber Security
    if any(k in q for k in ["cyber", "oxford", "tata"]):
        for c in completed:
            if "cyber" in c.get("name", "").lower() or "cyber" in c.get("category", "").lower():
                return c

    # Substring fallback
    for c in completed:
        if q in c.get("name", "").lower() or c.get("name", "").lower() in q:
            return c

    return None


def search_faqs(query: str) -> List[dict]:
    if not query or not str(query).strip():
        return []
    clean_q = str(query).strip().lower()
    query_tokens = [t for t in clean_q.split() if len(t) > 2]
    data = get_faqs_data()
    scored_results = []

    for category in data.values():
        if isinstance(category, list):
            for faq in category:
                if not isinstance(faq, dict):
                    continue
                q_text = faq.get("question", "").lower()
                q_id = faq.get("id", "").lower()
                a_text = faq.get("answer", "").lower()

                score = 0
                if clean_q in q_text:
                    score += 10
                if clean_q in q_id:
                    score += 8
                if clean_q in a_text:
                    score += 4

                for tok in query_tokens:
                    if tok in q_text:
                        score += 3
                    elif tok in q_id:
                        score += 2
                    elif tok in a_text:
                        score += 1

                if score > 0:
                    scored_results.append((score, faq))

    scored_results.sort(key=lambda x: x[0], reverse=True)
    seen_ids = set()
    deduped = []
    for _, faq in scored_results:
        fid = faq.get("id")
        if fid not in seen_ids:
            seen_ids.add(fid)
            deduped.append(faq)

    return deduped[:5]
