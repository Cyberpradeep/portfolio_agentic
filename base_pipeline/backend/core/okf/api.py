from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field

from config import OKF_ADMIN_TOKEN
from core.okf.importer import distill_memory_bundle
from core.okf.security import is_admin_authorized, require_admin_bearer
from core.okf.store import VALID_NODE_TYPES, VALID_VISIBILITIES, okf_store
from core.okf.sync import sync_github_to_okf, sync_now_md

okf_router = APIRouter(tags=["OKF"])


class OKFQueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=400)
    hops: int = Field(default=1, ge=1, le=2)
    limit: int = Field(default=5, ge=1, le=15)
    scope: str = Field(default="public")


class OKFUpsertNodeRequest(BaseModel):
    node_id: str = Field(..., min_length=2, max_length=120)
    node_type: str
    title: str = Field(..., min_length=1, max_length=200)
    summary: str = Field(default="", max_length=2000)
    aliases: List[str] = Field(default_factory=list)
    attributes: Dict[str, Any] = Field(default_factory=dict)
    visibility: str = Field(default="draft")
    maturity: str = Field(default="verified")
    source: str = Field(default="api_agent")


class OKFAddEdgeRequest(BaseModel):
    src_id: str
    rel_type: str
    dst_id: str
    weight: float = 1.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class OKFPromoteRequest(BaseModel):
    visibility: str = Field(default="public")


class OKFImportRequest(BaseModel):
    raw_text: str = Field(..., min_length=5, max_length=20000)
    source_provider: str = Field(default="external_agent")


@okf_router.get("/llms.txt", response_class=PlainTextResponse)
async def get_llms_txt():
    """LLM-readable public profile & OKF graph overview for ChatGPT, Grok, Claude, and crawlers."""
    okf_store.initialize()
    person = okf_store.get_node("person:pradeep_selladurai", scope="public")
    exps = okf_store.list_nodes(node_type="Experience", scope="public", limit=10)
    projs = okf_store.list_nodes(node_type="Project", scope="public", limit=25)
    prs = okf_store.list_nodes(node_type="OpenSourcePR", scope="public", limit=20)
    certs = okf_store.list_nodes(node_type="Certification", scope="public", limit=20)
    concepts = okf_store.list_nodes(node_type="Concept", scope="public", limit=10)

    lines = [
        "# Pradeep Selladurai — Ontology-Grounded Knowledge Profile (OKF)",
        "",
    ]
    if person:
        attrs = person.get("attributes") or {}
        edu = attrs.get("education") or {}
        lines.extend([
            f"- Name: {attrs.get('name', 'Pradeep Selladurai')}",
            f"- Role Focus: {', '.join(attrs.get('target_roles', ['AI Engineer', 'Agentic AI Engineer']))}",
            f"- Education: {edu.get('degree', '')}, {edu.get('institution', '')} (Graduating {edu.get('graduation_year', 2027)}, CGPA {edu.get('cgpa', '8.4')}, HSC {edu.get('hsc_percentage', '87%')})",
            f"- Portfolio: {attrs.get('portfolio_url', 'https://pradeep-twin.duckdns.org')}",
            f"- GitHub: {attrs.get('github', 'https://github.com/Cyberpradeep')}",
            f"- LinkedIn: {attrs.get('linkedin', 'https://www.linkedin.com/in/pradeepselladurai/')}",
            f"- Summary: {person.get('summary', '')}",
            "",
        ])

    lines.append("## Experience")
    for e in exps:
        lines.append(f"- {e['title']}: {e['summary']}")
    lines.append("")

    lines.append("## Projects & Engineering Systems")
    for p in projs:
        attrs = p.get("attributes") or {}
        repo = attrs.get("github_url") or "Private / Undisclosed Repository"
        live = f" | Live: {attrs['live_url']}" if attrs.get("live_url") else ""
        lines.append(f"- [{p.get('maturity', 'verified')}] {p['title']} ({repo}{live}): {p['summary']}")
    lines.append("")

    lines.append("## Open-Source Pull Requests")
    for pr in prs:
        attrs = pr.get("attributes") or {}
        lines.append(f"- {pr['title']} [{attrs.get('state', 'open')}] -> {attrs.get('url', '')}")
    lines.append("")

    lines.append("## Engineering Principles")
    for c in concepts:
        lines.append(f"- {c['title']}: {c['summary']}")
    lines.append("")

    lines.append("## Certifications")
    for cert in certs:
        lines.append(f"- {cert['title']}")
    lines.append("")

    lines.extend([
        "## Machine & Search Endpoints",
        "- Static HTML Profile & Schema: /profile",
        "- Full GEO Dossier: /llms-full.txt",
        "- Sitemap: /sitemap.xml",
        "- Public Graph JSON: /api/okf/public",
        "- Public Knowledge Query: POST /api/okf/query",
        "- OpenAPI Spec (ChatGPT Actions): /api/okf/openapi.json",
        "- Remote MCP Endpoint: /mcp",
    ])
    return "\n".join(lines)


@okf_router.get("/api/okf/public")
async def get_public_okf_snapshot():
    """Return the complete public-visibility OKF knowledge graph (never leaks private/draft nodes)."""
    okf_store.initialize()
    nodes = okf_store.list_nodes(scope="public", limit=250)
    public_ids = [n["id"] for n in nodes]
    _, edges = okf_store.get_neighbors(public_ids[:50], scope="public", limit=120)
    return {
        "scope": "public",
        "stats": okf_store.stats(),
        "nodes": nodes,
        "edges": edges,
    }


@okf_router.post("/api/okf/query")
async def query_okf_endpoint(
    body: OKFQueryRequest,
    authorization: Optional[str] = Header(default=None),
):
    """Query the OKF graph using FTS5 + 1-2 hop traversal. Owner scope requires Bearer auth."""
    req_scope = (body.scope or "public").strip().lower()
    if req_scope != "public":
        if not (OKF_ADMIN_TOKEN or "").strip() or not is_admin_authorized(authorization):
            raise HTTPException(status_code=401, detail="Valid OKF_ADMIN_TOKEN Bearer header required for non-public scope.")
        effective_scope = req_scope if req_scope in ("owner", "all") else "owner"
    else:
        effective_scope = "public"

    okf_store.initialize()
    return okf_store.query_knowledge(
        query=body.query,
        scope=effective_scope,
        hops=body.hops,
        limit=body.limit,
    )


@okf_router.post("/api/okf/nodes", dependencies=[Depends(require_admin_bearer)])
async def upsert_okf_node(body: OKFUpsertNodeRequest):
    if body.node_type not in VALID_NODE_TYPES:
        raise HTTPException(status_code=400, detail=f"Invalid node_type. Allowed: {VALID_NODE_TYPES}")
    if body.visibility not in VALID_VISIBILITIES:
        raise HTTPException(status_code=400, detail=f"Invalid visibility. Allowed: {VALID_VISIBILITIES}")
    okf_store.initialize()
    node = okf_store.upsert_node(
        node_id=body.node_id,
        node_type=body.node_type,
        title=body.title,
        summary=body.summary,
        aliases=body.aliases,
        attributes=body.attributes,
        visibility=body.visibility,
        maturity=body.maturity,
        source=body.source,
    )
    return {"ok": True, "node": node}


@okf_router.post("/api/okf/edges", dependencies=[Depends(require_admin_bearer)])
async def add_okf_edge(body: OKFAddEdgeRequest):
    okf_store.initialize()
    ok = okf_store.add_edge(body.src_id, body.rel_type, body.dst_id, weight=body.weight, metadata=body.metadata)
    if not ok:
        raise HTTPException(status_code=400, detail="Could not create edge (verify node IDs exist).")
    return {"ok": True}


@okf_router.get("/api/okf/drafts", dependencies=[Depends(require_admin_bearer)])
async def list_okf_drafts():
    okf_store.initialize()
    drafts = okf_store.list_nodes(visibility_exact="draft", scope="all", limit=100)
    return {"count": len(drafts), "drafts": drafts}


@okf_router.post("/api/okf/drafts/{node_id}/promote", dependencies=[Depends(require_admin_bearer)])
async def promote_okf_draft(node_id: str, body: OKFPromoteRequest):
    if body.visibility not in VALID_VISIBILITIES:
        raise HTTPException(status_code=400, detail=f"Invalid visibility. Allowed: {VALID_VISIBILITIES}")
    okf_store.initialize()
    updated = okf_store.promote_node(node_id, body.visibility)
    if not updated:
        raise HTTPException(status_code=404, detail="Node not found")
    return {"ok": True, "node": updated}


@okf_router.post("/api/okf/import", dependencies=[Depends(require_admin_bearer)])
async def import_okf_memory(body: OKFImportRequest):
    return await distill_memory_bundle(body.raw_text, source_provider=body.source_provider, store=okf_store)


@okf_router.post("/api/okf/sync", dependencies=[Depends(require_admin_bearer)])
async def trigger_okf_sync():
    gh_res = await sync_github_to_okf(okf_store)
    now_res = await sync_now_md(okf_store)
    return {"ok": True, "github": gh_res, "now_md": now_res}


@okf_router.get("/api/okf/openapi.json")
async def get_okf_actions_openapi(request: Request):
    """Focused OpenAPI 3.1.0 spec for ChatGPT Custom GPT Actions & external REST agents."""
    base_url = str(request.base_url).rstrip("/")
    spec = {
        "openapi": "3.1.0",
        "info": {
            "title": "Pradeep Selladurai OKF Brain API",
            "version": "2.0.0",
            "description": "Ontology-grounded knowledge graph API for reading public portfolio state and updating owner-scoped memories.",
        },
        "servers": [{"url": base_url}],
        "components": {
            "securitySchemes": {
                "BearerAuth": {"type": "http", "scheme": "bearer"}
            }
        },
        "paths": {
            "/api/okf/public": {
                "get": {
                    "operationId": "getPublicKnowledgeGraph",
                    "summary": "Read the full public OKF profile, projects, skills, PRs, and milestones.",
                    "responses": {"200": {"description": "Public OKF snapshot"}},
                }
            },
            "/api/okf/query": {
                "post": {
                    "operationId": "queryKnowledgeGraph",
                    "summary": "Search OKF nodes and 1-2 hop relationships.",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["query"],
                                    "properties": {
                                        "query": {"type": "string"},
                                        "hops": {"type": "integer", "default": 1},
                                        "limit": {"type": "integer", "default": 5},
                                        "scope": {"type": "string", "enum": ["public", "owner", "all"], "default": "public"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "Matched nodes and edges"}},
                }
            },
            "/api/okf/nodes": {
                "post": {
                    "operationId": "upsertKnowledgeNode",
                    "summary": "Create or update an OKF node (Admin Bearer token required).",
                    "security": [{"BearerAuth": []}],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["node_id", "node_type", "title"],
                                    "properties": {
                                        "node_id": {"type": "string"},
                                        "node_type": {"type": "string"},
                                        "title": {"type": "string"},
                                        "summary": {"type": "string"},
                                        "visibility": {"type": "string", "enum": ["public", "private", "draft"], "default": "draft"},
                                        "maturity": {"type": "string", "default": "verified"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "Upserted node"}},
                }
            },
            "/api/okf/import": {
                "post": {
                    "operationId": "importMemoryNotes",
                    "summary": "Distill raw conversation notes into staged draft OKF nodes (Admin Bearer token required).",
                    "security": [{"BearerAuth": []}],
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["raw_text"],
                                    "properties": {
                                        "raw_text": {"type": "string"},
                                        "source_provider": {"type": "string", "default": "chatgpt"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {"200": {"description": "Imported draft nodes"}},
                }
            },
        },
    }
    return JSONResponse(spec)
