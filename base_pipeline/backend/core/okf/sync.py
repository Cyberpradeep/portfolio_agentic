import asyncio
from datetime import datetime, timezone
import re
from typing import Any, Dict, List, Optional, Tuple

import httpx

from config import GITHUB_USERNAME, NOW_MD_URL
from core.okf.store import OKFStore
from core.services.github_service import get_pull_request_status, get_recent_pushed_repos

TRACKED_PUBLIC_REPOS = {
    "portfolio_agentic",
    "ZeroKey",
    "proteus",
    "Agent-Skills",
    "AI_English_Tutor_Conversational_AI",
    "expense-tracking",
    "GenAI_Coaach_ChatBot",
    "pizza-agent-azure-foundry",
}

# Only parse GitHub PR URLs for already-seeded OpenSourcePR nodes (never fabricate PRs)
_PR_URL_RE = re.compile(r"https?://github\.com/([^/]+/[^/]+)/pull/(\d+)")


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _extract_repo_and_pr(url: str) -> Optional[Tuple[str, int]]:
    match = _PR_URL_RE.match((url or "").strip())
    if not match:
        return None
    return match.group(1), int(match.group(2))


async def sync_github_to_okf(store: OKFStore) -> Dict[str, Any]:
    """Refresh public GitHubRepo and tracked OpenSourcePR statuses into OKF."""
    store.initialize()
    repos_updated = 0
    prs_updated = 0

    try:
        repos_resp = await get_recent_pushed_repos(limit=12)
        repos: List[Dict[str, Any]] = repos_resp.get("repos", []) if isinstance(repos_resp, dict) else (repos_resp or [])
        for repo in repos or []:
            name = (repo.get("name") or "").strip()
            if not name:
                continue
            node_id = f"repo:{name.lower()}"
            stars = int(repo.get("stargazers_count", 0) or 0)
            lang = repo.get("language") or "Multi-language"
            desc = (repo.get("description") or "").strip()
            html_url = repo.get("html_url") or f"https://github.com/{GITHUB_USERNAME}/{name}"
            pushed_at = repo.get("pushed_at") or ""

            store.upsert_node(
                node_id=node_id,
                node_type="GitHubRepo",
                title=f"{GITHUB_USERNAME}/{name}",
                summary=desc or f"Public GitHub repository {GITHUB_USERNAME}/{name} ({lang}, {stars} stars).",
                aliases=[name, f"{GITHUB_USERNAME}/{name}"],
                attributes={
                    "name": name,
                    "url": html_url,
                    "language": lang,
                    "stars": stars,
                    "pushed_at": pushed_at,
                },
                visibility="public",
                maturity="verified",
                source="github_sync",
            )
            store.add_edge("person:pradeep_selladurai", "MAINTAINS", node_id)
            repos_updated += 1
    except Exception as exc:
        print(f"[OKF_SYNC] GitHub repo sync warning: {exc}")

    try:
        pr_nodes = store.list_nodes(node_type="OpenSourcePR", scope="public", limit=30)
        for pr in pr_nodes:
            attrs = pr.get("attributes") or {}
            parsed = _extract_repo_and_pr(attrs.get("url", ""))
            if not parsed:
                continue
            repo_slug, pr_num = parsed
            res = await get_pull_request_status(repo_slug, pr_num)
            if not res.get("ok"):
                continue
            new_state = res.get("state", attrs.get("state", "open"))
            updated_attrs = dict(attrs)
            updated_attrs["state"] = new_state
            updated_attrs["verified_date"] = _utc_now_iso()[:10]
            if res.get("title"):
                updated_attrs["upstream_title"] = res["title"]
            store.upsert_node(
                node_id=pr["id"],
                node_type="OpenSourcePR",
                title=pr["title"],
                summary=f"Pull request {pr['title']} — live GitHub status: {new_state}.",
                aliases=pr.get("aliases") or [pr["title"]],
                attributes=updated_attrs,
                visibility="public",
                maturity="verified",
                source="github_sync",
            )
            prs_updated += 1
    except Exception as exc:
        print(f"[OKF_SYNC] GitHub PR sync warning: {exc}")

    store.set_sync_state("last_github_sync_at", _utc_now_iso())
    return {"repos_updated": repos_updated, "prs_updated": prs_updated}


async def sync_now_md(store: OKFStore, url: str = NOW_MD_URL) -> Dict[str, Any]:
    """Fetch an optional remote now.md / current-focus markdown feed into public LogEntry nodes."""
    target = (url or "").strip()
    if not target:
        return {"skipped": True, "reason": "NOW_MD_URL not configured"}

    store.initialize()
    try:
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            resp = await client.get(target)
        if resp.status_code != 200:
            return {"ok": False, "status_code": resp.status_code}
        raw = resp.text.strip()
        if not raw:
            return {"ok": False, "reason": "empty now.md"}

        lines = [line.strip("-* \t") for line in raw.splitlines() if line.strip() and not line.strip().startswith("#")]
        bullets = lines[:6]
        summary = " | ".join(bullets) if bullets else raw[:400]
        store.upsert_node(
            node_id="log:now_md_live",
            node_type="LogEntry",
            title="Current Focus (now.md Live Feed)",
            summary=summary[:600],
            aliases=["now.md", "Current Focus", "Live Updates"],
            attributes={"source_url": target, "bullets": bullets, "synced_at": _utc_now_iso()},
            visibility="public",
            maturity="verified",
            source="now_md_sync",
        )
        store.add_edge("person:pradeep_selladurai", "LOGGED", "log:now_md_live")
        store.set_sync_state("last_now_md_sync_at", _utc_now_iso())
        return {"ok": True, "bullets": len(bullets)}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


async def run_periodic_okf_sync(store: OKFStore, interval_seconds: int = 1800) -> None:
    """Background async loop refreshing GitHub & now.md into OKF without blocking startup."""
    interval = max(120, int(interval_seconds or 1800))
    # Give uvicorn a couple seconds to finish booting cleanly before first network sync
    await asyncio.sleep(3)
    while True:
        try:
            res = await sync_github_to_okf(store)
            print(f"[OKF_SYNC] GitHub refresh complete: {res}")
            if NOW_MD_URL:
                now_res = await sync_now_md(store, NOW_MD_URL)
                print(f"[OKF_SYNC] now.md refresh: {now_res}")
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            print(f"[OKF_SYNC] Periodic loop error: {exc}")
        await asyncio.sleep(interval)
