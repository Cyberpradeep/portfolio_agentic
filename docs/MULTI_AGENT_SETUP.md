# Multi-Agent OKF Connection Guide

Your live Digital Twin hosts a persistent **SQLite + FTS5 Ontology-grounded Knowledge Framework (`okf.db`)** at `https://pradeep-twin.duckdns.org` with strict `public` / `private` / `draft` isolation.

## 1. Set Your Admin Token in `.env`

Generate a strong token locally or on OCI:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Add to `base_pipeline/.env`:

```env
OKF_ADMIN_TOKEN=your_generated_token_here
# Optional: URL to a public raw markdown now.md / Gist file synced every 30m
NOW_MD_URL=
```

All public endpoints (`/llms.txt`, `/api/okf/public`, unauthenticated `/api/okf/query`, visitor chat) **strictly return `visibility="public"` nodes only**. Write endpoints and `private` / `draft` memories fail closed without `Authorization: Bearer <OKF_ADMIN_TOKEN>`.

---

## 2. Connect Google Antigravity (`mcp_config.json`)

Add this remote HTTP MCP server entry to your Antigravity `mcp_config.json`:

```json
{
  "mcpServers": {
    "pradeep-okf-brain": {
      "serverUrl": "https://pradeep-twin.duckdns.org/mcp",
      "headers": {
        "Authorization": "Bearer YOUR_OKF_ADMIN_TOKEN"
      }
    }
  }
}
```

Available MCP tools:
- `okf_search` (FTS5 + 1–2 hop graph traversal)
- `okf_get_entity` (node + neighborhood)
- `okf_upsert_node` / `okf_add_edge`
- `okf_log_now` (append a public milestone / live update)
- `okf_list_drafts` / `okf_promote_draft` (review & publish staged drafts)

---

## 3. Connect Claude (Claude Desktop / Custom Connector)

- **Remote Connector URL:** `https://pradeep-twin.duckdns.org/mcp`
- **Authorization Header:** `Bearer YOUR_OKF_ADMIN_TOKEN`
- Or via `mcp-remote` in `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "pradeep-okf-brain": {
      "command": "npx",
      "args": [
        "-y",
        "mcp-remote",
        "https://pradeep-twin.duckdns.org/mcp",
        "--header",
        "Authorization: Bearer YOUR_OKF_ADMIN_TOKEN"
      ]
    }
  }
}
```

---

## 4. Connect ChatGPT (Custom GPT Actions)

1. Open **ChatGPT -> Explore GPTs -> Create -> Configure -> Actions -> Import from URL**.
2. Paste:
   ```text
   https://pradeep-twin.duckdns.org/api/okf/openapi.json
   ```
3. Under **Authentication**, pick **API Key -> Bearer** and paste `YOUR_OKF_ADMIN_TOKEN`.
4. ChatGPT can now query your graph (`queryKnowledgeGraph`), import distilled notes (`importMemoryNotes`), and stage updates into `draft` visibility.

---

## 5. Connect Grok / Other Web Agents

- Point Grok / Perplexity / external assistants at:
  - `https://pradeep-twin.duckdns.org/llms.txt` (human & LLM-friendly canonical overview)
  - `https://pradeep-twin.duckdns.org/api/okf/public` (structured JSON graph)
- To ingest insights distilled from Grok or any external chat into your brain safely as `draft` nodes:

```bash
curl -X POST https://pradeep-twin.duckdns.org/api/okf/import \
  -H "Authorization: Bearer YOUR_OKF_ADMIN_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"source_provider":"grok","raw_text":"Paste distilled takeaways here..."}'
```
