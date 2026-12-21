import asyncio
import json
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import JSONResponse, StreamingResponse

from core.okf.security import is_admin_authorized
from core.okf.store import VALID_NODE_TYPES, VALID_VISIBILITIES, okf_store

mcp_router = APIRouter(tags=["MCP"])

PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS: List[Dict[str, Any]] = [
    {
        "name": "okf_search",
        "description": "Hybrid FTS5 + 1-2 hop graph search over Pradeep's OKF knowledge graph. Unauthenticated callers receive public nodes only; admin Bearer token enables owner-private + draft nodes.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Search query (project, skill, concept, PR, etc.)"},
                "hops": {"type": "integer", "description": "Traversal hops (1 or 2)", "default": 1},
                "limit": {"type": "integer", "description": "Max seed matches (1-15)", "default": 5},
                "scope": {"type": "string", "enum": ["public", "owner", "all"], "default": "public"},
            },
            "required": ["query"],
        },
    },
    {
        "name": "okf_get_entity",
        "description": "Fetch a specific OKF node by ID along with its 1-hop incoming and outgoing relationships.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string", "description": "Exact node ID, e.g. 'proj:zerokey' or 'person:pradeep_selladurai'"},
                "scope": {"type": "string", "enum": ["public", "owner", "all"], "default": "public"},
            },
            "required": ["node_id"],
        },
    },
    {
        "name": "okf_upsert_node",
        "description": "[Admin Bearer Required] Create or update a node in the OKF knowledge graph.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string"},
                "node_type": {"type": "string", "enum": list(VALID_NODE_TYPES)},
                "title": {"type": "string"},
                "summary": {"type": "string"},
                "aliases": {"type": "array", "items": {"type": "string"}},
                "attributes": {"type": "object"},
                "visibility": {"type": "string", "enum": list(VALID_VISIBILITIES), "default": "draft"},
                "maturity": {"type": "string", "default": "verified"},
                "source": {"type": "string", "default": "mcp_agent"},
            },
            "required": ["node_id", "node_type", "title"],
        },
    },
    {
        "name": "okf_add_edge",
        "description": "[Admin Bearer Required] Link two OKF nodes with a typed relationship.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "src_id": {"type": "string"},
                "rel_type": {"type": "string"},
                "dst_id": {"type": "string"},
                "weight": {"type": "number", "default": 1.0},
                "metadata": {"type": "object"},
            },
            "required": ["src_id", "rel_type", "dst_id"],
        },
    },
    {
        "name": "okf_log_now",
        "description": "[Admin Bearer Required] Append a public LogEntry update (current work, milestone, release) and link it to Pradeep.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "slug": {"type": "string", "description": "Short identifier e.g. 'stage2_live'"},
                "title": {"type": "string"},
                "summary": {"type": "string"},
                "visibility": {"type": "string", "enum": ["public", "private", "draft"], "default": "public"},
            },
            "required": ["slug", "title", "summary"],
        },
    },
    {
        "name": "okf_list_drafts",
        "description": "[Admin Bearer Required] List staged draft OKF nodes awaiting review/promotion.",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "okf_promote_draft",
        "description": "[Admin Bearer Required] Promote or change visibility of a node ('public', 'private', or 'draft').",
        "inputSchema": {
            "type": "object",
            "properties": {
                "node_id": {"type": "string"},
                "visibility": {"type": "string", "enum": list(VALID_VISIBILITIES), "default": "public"},
            },
            "required": ["node_id"],
        },
    },
]

_sse_sessions: Dict[str, asyncio.Queue] = {}
MAX_MCP_SSE_SESSIONS = 20


def _jsonrpc_ok(req_id: Any, result: Any) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_err(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _effective_scope(requested: str, admin: bool) -> str:
    req = (requested or "public").strip().lower()
    if admin and req in ("public", "owner", "all"):
        return req
    return "public"


def _dispatch_tool_call(name: str, args: Dict[str, Any], admin: bool) -> Dict[str, Any]:
    okf_store.initialize()

    if name == "okf_search":
        req_scope = (args.get("scope") or "public").strip().lower()
        if req_scope != "public" and not admin:
            return {"error": "Unauthorized: admin Bearer token required for non-public scopes."}
        scope = _effective_scope(req_scope, admin)
        res = okf_store.query_knowledge(
            query=str(args.get("query", "")),
            scope=scope,
            hops=min(2, max(1, int(args.get("hops", 1) or 1))),
            limit=min(15, max(1, int(args.get("limit", 5) or 5))),
        )
        return res

    if name == "okf_get_entity":
        req_scope = (args.get("scope") or "public").strip().lower()
        if req_scope != "public" and not admin:
            return {"error": "Unauthorized: admin Bearer token required for non-public scopes."}
        scope = _effective_scope(req_scope, admin)
        nid = str(args.get("node_id", "")).strip()
        node = okf_store.get_node(nid, scope=scope)
        if not node:
            return {"found": False, "node_id": nid}
        neighbors, edges = okf_store.get_neighbors([nid], scope=scope, limit=20)
        return {"found": True, "node": node, "neighbors": neighbors, "edges": edges}

    # All write / draft tools require admin authorization
    if not admin:
        return {"error": f"Unauthorized: tool '{name}' requires valid OKF_ADMIN_TOKEN Bearer authorization."}

    if name == "okf_upsert_node":
        node = okf_store.upsert_node(
            node_id=str(args["node_id"]),
            node_type=str(args["node_type"]),
            title=str(args["title"]),
            summary=str(args.get("summary", "")),
            aliases=args.get("aliases") or [],
            attributes=args.get("attributes") or {},
            visibility=str(args.get("visibility", "draft")),
            maturity=str(args.get("maturity", "verified")),
            source=str(args.get("source", "mcp_agent")),
        )
        return {"ok": True, "node": node}

    if name == "okf_add_edge":
        created = okf_store.add_edge(
            src_id=str(args["src_id"]),
            rel_type=str(args["rel_type"]),
            dst_id=str(args["dst_id"]),
            weight=float(args.get("weight", 1.0)),
            metadata=args.get("metadata") or {},
        )
        return {"ok": created}

    if name == "okf_log_now":
        slug = str(args["slug"]).strip().lower().replace(" ", "_")
        nid = f"log:{slug}"
        node = okf_store.upsert_node(
            node_id=nid,
            node_type="LogEntry",
            title=str(args["title"]),
            summary=str(args["summary"]),
            aliases=[str(args["title"])],
            attributes={"slug": slug},
            visibility=str(args.get("visibility", "public")),
            maturity="verified",
            source="mcp_log_now",
        )
        okf_store.add_edge("person:pradeep_selladurai", "LOGGED", nid)
        return {"ok": True, "node": node}

    if name == "okf_list_drafts":
        drafts = okf_store.list_nodes(visibility_exact="draft", scope="all", limit=50)
        return {"count": len(drafts), "drafts": drafts}

    if name == "okf_promote_draft":
        updated = okf_store.promote_node(
            str(args["node_id"]),
            str(args.get("visibility", "public")),
        )
        if not updated:
            return {"ok": False, "error": "Node not found"}
        return {"ok": True, "node": updated}

    return {"error": f"Unknown tool: {name}"}


def handle_mcp_jsonrpc(payload: Dict[str, Any], admin: bool) -> Optional[Dict[str, Any]]:
    method = payload.get("method", "")
    req_id = payload.get("id")
    params = payload.get("params") or {}

    # JSON-RPC notifications have no id and need no reply body
    if method == "notifications/initialized" or (method.startswith("notifications/") and req_id is None):
        return None

    if method == "initialize":
        return _jsonrpc_ok(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False, "listChanged": False},
            },
            "serverInfo": {"name": "pradeep-okf-brain", "version": "2.0.0"},
        })

    if method == "ping":
        return _jsonrpc_ok(req_id, {})

    if method == "tools/list":
        return _jsonrpc_ok(req_id, {"tools": MCP_TOOLS})

    if method == "tools/call":
        tool_name = params.get("name", "")
        tool_args = params.get("arguments") or {}
        if tool_name not in {t["name"] for t in MCP_TOOLS}:
            return _jsonrpc_err(req_id, -32601, f"Tool not found: {tool_name}")
        try:
            output = _dispatch_tool_call(tool_name, tool_args, admin=admin)
            is_err = bool(output.get("error"))
            return _jsonrpc_ok(req_id, {
                "content": [{"type": "text", "text": json.dumps(output, indent=2)}],
                "isError": is_err,
            })
        except Exception as exc:
            return _jsonrpc_ok(req_id, {
                "content": [{"type": "text", "text": json.dumps({"error": str(exc)})}],
                "isError": True,
            })

    if method == "resources/list":
        return _jsonrpc_ok(req_id, {
            "resources": [
                {
                    "uri": "okf://public/profile",
                    "name": "Pradeep Selladurai Public OKF Snapshot",
                    "mimeType": "application/json",
                }
            ]
        })

    if method == "resources/read":
        uri = params.get("uri", "")
        if uri == "okf://public/profile":
            nodes = okf_store.list_nodes(scope="public", limit=100)
            return _jsonrpc_ok(req_id, {
                "contents": [{
                    "uri": uri,
                    "mimeType": "application/json",
                    "text": json.dumps({"nodes": nodes}, indent=2),
                }]
            })
        return _jsonrpc_err(req_id, -32002, f"Resource not found: {uri}")

    return _jsonrpc_err(req_id, -32601, f"Method not supported: {method}")


@mcp_router.get("/mcp")
async def mcp_sse_stream(request: Request):
    """SSE transport endpoint for remote MCP clients that open GET /mcp."""
    if len(_sse_sessions) >= MAX_MCP_SSE_SESSIONS:
        return JSONResponse({"error": "Too many concurrent MCP SSE sessions."}, status_code=429)
    session_id = uuid.uuid4().hex
    queue: asyncio.Queue = asyncio.Queue(maxsize=32)
    _sse_sessions[session_id] = queue

    async def event_generator():
        try:
            yield f"event: endpoint\ndata: /mcp/messages?session_id={session_id}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"event: message\ndata: {json.dumps(msg)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            _sse_sessions.pop(session_id, None)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )


@mcp_router.post("/mcp")
async def mcp_streamable_http(
    request: Request,
    authorization: Optional[str] = Header(default=None),
):
    """Streamable HTTP JSON-RPC endpoint for remote MCP clients (Antigravity, Claude, etc.)."""
    admin = is_admin_authorized(authorization)
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(_jsonrpc_err(None, -32700, "Invalid JSON payload"), status_code=400)

    if isinstance(body, list):
        replies = [r for item in body if (r := handle_mcp_jsonrpc(item, admin)) is not None]
        return JSONResponse(replies)

    reply = handle_mcp_jsonrpc(body, admin)
    if reply is None:
        return JSONResponse({}, status_code=202)
    return JSONResponse(reply)


@mcp_router.post("/mcp/messages")
async def mcp_sse_post(
    request: Request,
    session_id: str = Query(...),
    authorization: Optional[str] = Header(default=None),
):
    """Legacy SSE POST message handler forwarding JSON-RPC replies onto the SSE stream."""
    admin = is_admin_authorized(authorization)
    queue = _sse_sessions.get(session_id)
    if not queue:
        return JSONResponse({"error": "Unknown MCP SSE session_id"}, status_code=404)
    body = await request.json()
    reply = handle_mcp_jsonrpc(body, admin)
    if reply is not None:
        await queue.put(reply)
    return JSONResponse({"accepted": True}, status_code=202)
