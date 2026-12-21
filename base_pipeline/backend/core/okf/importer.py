import json
from typing import Any, Dict, List

from openai import AsyncOpenAI

from config import GROQ_API_KEY, GROQ_MODEL
from core.okf.store import OKFStore, VALID_NODE_TYPES, okf_store

_GROQ_BASE_URL = "https://api.groq.com/openai/v1"

_EXTRACTION_PROMPT = """You are an Ontology Knowledge Extractor for Pradeep Selladurai's OKF graph.
Extract structured factual nodes and relationships from the supplied text/transcript.

Allowed node types: Project, Skill, Concept, Experience, Certification, OpenSourcePR, LogEntry, MemoryFact.
Rules:
1. Only extract explicitly stated facts. Do NOT invent URLs, metrics, companies, or merge statuses.
2. Exclude secrets, API keys, passwords, bank/balance numbers, SSH keys, or personal health/family topics.
3. Return strict JSON with keys:
{
  "nodes": [
    {
      "id": "type_prefix:snake_case_slug",
      "type": "Project|Skill|Concept|Experience|Certification|OpenSourcePR|LogEntry|MemoryFact",
      "title": "Short clean title",
      "summary": "1-2 concise factual sentences",
      "aliases": ["optional", "aliases"],
      "maturity": "deployed|experimental|learning|verified|draft",
      "attributes": {}
    }
  ],
  "edges": [
    {"src": "node_id", "rel": "BUILT|USES|DEMONSTRATES|CONTRIBUTED_TO|LOGGED|PREFERS", "dst": "node_id"}
  ]
}
"""


async def distill_memory_bundle(
    raw_text: str,
    source_provider: str = "external_agent",
    store: OKFStore = okf_store,
) -> Dict[str, Any]:
    """Distill raw notes/transcripts into visibility='draft' OKF nodes using Groq."""
    text = (raw_text or "").strip()
    if not text:
        return {"imported_nodes": [], "imported_edges": 0, "error": "raw_text is empty"}
    if not (GROQ_API_KEY or "").strip():
        return {"imported_nodes": [], "imported_edges": 0, "error": "GROQ_API_KEY not configured"}

    store.initialize()
    client = AsyncOpenAI(base_url=_GROQ_BASE_URL, api_key=GROQ_API_KEY)
    resp = await client.chat.completions.create(
        model=GROQ_MODEL,
        messages=[
            {"role": "system", "content": _EXTRACTION_PROMPT},
            {"role": "user", "content": f"Source provider: {source_provider}\n\n{text[:12000]}"},
        ],
        temperature=0.1,
        max_tokens=1500,
        response_format={"type": "json_object"},
    )
    raw_json = resp.choices[0].message.content or "{}"
    try:
        parsed = json.loads(raw_json)
    except Exception:
        return {"imported_nodes": [], "imported_edges": 0, "error": "Failed to parse extractor JSON"}

    imported_nodes: List[Dict[str, Any]] = []
    for item in parsed.get("nodes", [])[:20]:
        nid = (item.get("id") or "").strip().lower().replace(" ", "_")
        ntype = item.get("type", "MemoryFact")
        title = (item.get("title") or "").strip()
        if not nid or not title or ntype not in VALID_NODE_TYPES:
            continue
        node = store.upsert_node(
            node_id=nid,
            node_type=ntype,
            title=title,
            summary=(item.get("summary") or "").strip(),
            aliases=item.get("aliases") or [],
            attributes=item.get("attributes") or {},
            visibility="draft",  # Strict fail-closed staging: drafts never go public automatically
            maturity=(item.get("maturity") or "draft").strip(),
            source=f"import:{source_provider}",
            confidence=0.85,
        )
        imported_nodes.append({"id": node["id"], "type": node["type"], "title": node["title"], "visibility": node["visibility"]})

    edges_added = 0
    for edge in parsed.get("edges", [])[:40]:
        src = (edge.get("src") or "").strip()
        rel = (edge.get("rel") or "").strip().upper()
        dst = (edge.get("dst") or "").strip()
        if src and rel and dst:
            if store.add_edge(src, rel, dst, metadata={"source": f"import:{source_provider}"}):
                edges_added += 1

    return {
        "imported_nodes": imported_nodes,
        "imported_edges": edges_added,
        "note": "All imported nodes are staged with visibility='draft'. Use okf_promote_draft or /api/okf/drafts/{id}/promote to publish.",
    }
