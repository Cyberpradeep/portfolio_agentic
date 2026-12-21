import json
import time
from typing import Any, Dict, List

from openai import AsyncOpenAI

from config import GROQ_API_KEY, GROQ_MODEL
from core.okf.store import okf_store

_GROQ_BASE_URL = "https://api.groq.com/openai/v1"

_FIT_SYSTEM_PROMPT = """You are Pradeep Selladurai's Technical Fit Analyst.
Evaluate how well Pradeep's VERIFIED PUBLIC OKF knowledge graph matches the submitted Job Description or Role.

STRICT GROUNDING RULES:
1. Only cite projects, skills, certifications, and PRs present in the supplied PUBLIC OKF context.
2. NEVER invent metrics, companies, repo links for private Elverve projects, or claim unmerged PRs are merged.
3. Label Elverve projects honestly as internal/client internship work (developed & tested; repos private).
4. Explicitly state real gaps where the JD asks for experience Pradeep has not demonstrated yet (for example, multi-year enterprise Kubernetes SRE or deep Rust systems if absent).
5. Return strict JSON with schema:
{
  "target_role": "Parsed role title",
  "fit_tier": "Strong Match | Good Match | Partial Match | Stretch",
  "summary": "2 concise, mechanism-first sentences evaluating fit honestly",
  "matched_evidence": [
    {"requirement": "JD requirement", "proof": "Concrete project/skill/cert from OKF", "okf_id": "node_id"}
  ],
  "gaps_or_ramps": ["Honest gap or ramp-up area"],
  "recommended_deep_dives": ["Project or system name to inspect next"]
}
"""


async def analyze_role_fit(jd_text: str) -> Dict[str, Any]:
    """Analyze a job description strictly against public OKF graph nodes."""
    t0 = time.perf_counter()
    clean_jd = (jd_text or "").strip()
    if not clean_jd:
        raise ValueError("Job description text cannot be empty.")

    okf_store.initialize()
    # Combine semantic FTS search on JD keywords with full public projects, skills, certs, PRs
    search_res = okf_store.query_knowledge(clean_jd[:300], scope="public", hops=1, limit=6)
    public_projects = okf_store.list_nodes(node_type="Project", scope="public", limit=18)
    public_skills = okf_store.list_nodes(node_type="Skill", scope="public", limit=30)
    public_certs = okf_store.list_nodes(node_type="Certification", scope="public", limit=12)
    public_prs = okf_store.list_nodes(node_type="OpenSourcePR", scope="public", limit=12)
    public_exp = okf_store.list_nodes(node_type="Experience", scope="public", limit=6)

    retrieved_ids: List[str] = list(search_res.get("retrieved_ids", []))
    for n in public_projects[:10]:
        if n["id"] not in retrieved_ids:
            retrieved_ids.append(n["id"])

    compact_context = {
        "education": "B.E. CSE (Cyber Security), Muthayammal Engineering College, CGPA 8.4, Graduating 2027",
        "experience": [{"id": e["id"], "title": e["title"], "summary": e["summary"]} for e in public_exp],
        "projects": [
            {
                "id": p["id"],
                "title": p["title"],
                "maturity": p.get("maturity", ""),
                "github_url": (p.get("attributes") or {}).get("github_url"),
                "tech_stack": (p.get("attributes") or {}).get("tech_stack", []),
                "summary": p["summary"],
            }
            for p in public_projects
        ],
        "skills": [s["title"] for s in public_skills],
        "certifications": [c["title"] for c in public_certs],
        "open_source_prs": [
            {"id": pr["id"], "title": pr["title"], "state": (pr.get("attributes") or {}).get("state", "open")}
            for pr in public_prs
        ],
    }

    if not (GROQ_API_KEY or "").strip():
        # Deterministic keyword fallback if no API key configured (e.g. offline test)
        matched_ids = search_res.get("retrieved_ids", [])[:5]
        return {
            "target_role": "AI / Agentic Engineer",
            "fit_tier": "Good Match",
            "summary": "Deterministic local OKF match completed without LLM key.",
            "matched_evidence": [
                {"requirement": "Matched OKF nodes", "proof": n["title"], "okf_id": n["id"]}
                for n in search_res.get("matched_nodes", [])[:4]
            ],
            "gaps_or_ramps": ["Set GROQ_API_KEY for full semantic JD breakdown."],
            "recommended_deep_dives": [n["title"] for n in public_projects[:3]],
            "okf_nodes_retrieved": matched_ids,
            "latency_ms": round((time.perf_counter() - t0) * 1000, 1),
        }

    client = AsyncOpenAI(base_url=_GROQ_BASE_URL, api_key=GROQ_API_KEY)
    resp = await client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": _FIT_SYSTEM_PROMPT},
            {
                "role": "user",
                "content": (
                    f"JOB DESCRIPTION / ROLE QUERY:\n{clean_jd[:6000]}\n\n"
                    f"PUBLIC OKF CONTEXT:\n{json.dumps(compact_context)}"
                ),
            },
        ],
        temperature=0.2,
        max_tokens=900,
        response_format={"type": "json_object"},
    )
    raw = resp.choices[0].message.content or "{}"
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = {
            "target_role": "Requested Role",
            "fit_tier": "Good Match",
            "summary": raw[:400],
            "matched_evidence": [],
            "gaps_or_ramps": [],
            "recommended_deep_dives": [],
        }

    id_to_name = {p["id"]: (p.get("attributes") or {}).get("name") or p["title"] for p in public_projects}
    dives = parsed.get("recommended_deep_dives") or []
    parsed["recommended_deep_dives"] = [id_to_name.get(str(d).strip(), str(d).strip()) for d in dives]
    parsed["okf_nodes_retrieved"] = retrieved_ids[:12]
    parsed["latency_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    return parsed
