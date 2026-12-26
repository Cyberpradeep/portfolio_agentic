"""
Lightweight in-memory sliding-window rate limiter and WebSocket IP/global concurrency guard.
Designed for single-worker async FastAPI deployments without external Redis overhead.
"""

import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple
from fastapi import Request, WebSocket


def get_client_ip(conn: Request | WebSocket) -> str:
    """Resolve real client IP, honoring reverse-proxy headers safely (Caddy / OCI)."""
    real_ip = conn.headers.get("x-real-ip")
    if real_ip and real_ip.strip():
        return real_ip.strip()
    forwarded = conn.headers.get("x-forwarded-for")
    if forwarded:
        # Use the rightmost entry appended by the trusted edge proxy to resist client spoofing
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if parts:
            return parts[-1]
    if conn.client and conn.client.host:
        return conn.client.host
    return "unknown"


class SlidingWindowRateLimiter:
    """Per-bucket sliding-window rate limiter (per-IP) with stale-key eviction."""

    def __init__(self, max_keys: int = 4096):
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._max_keys = max_keys
        self._last_prune = time.monotonic()

    def _prune_stale(self, now: float, window_seconds: float) -> None:
        cutoff = now - window_seconds
        empty_keys = []
        for k, dq in self._hits.items():
            while dq and dq[0] <= cutoff:
                dq.popleft()
            if not dq:
                empty_keys.append(k)
        for k in empty_keys:
            self._hits.pop(k, None)
        self._last_prune = now

    def allow(self, bucket: str, ip: str, limit: int, window_seconds: float = 60.0) -> Tuple[bool, int]:
        if limit <= 0:
            return True, 0
        now = time.monotonic()
        if (now - self._last_prune) >= 300.0 or len(self._hits) >= self._max_keys:
            self._prune_stale(now, window_seconds)
        key = f"{bucket}:{ip}"
        q = self._hits[key]
        cutoff = now - window_seconds
        while q and q[0] <= cutoff:
            q.popleft()
        if len(q) >= limit:
            retry_after = max(1, int(window_seconds - (now - q[0])))
            return False, retry_after
        q.append(now)
        return True, 0


class VoiceConcurrencyGuard:
    """Tracks active WebSocket voice sessions per IP and globally."""

    def __init__(self, max_total: int = 10, max_per_ip: int = 2):
        self.max_total = max_total
        self.max_per_ip = max_per_ip
        self._active_total = 0
        self._per_ip: Dict[str, int] = defaultdict(int)

    def try_acquire(self, ip: str) -> Tuple[bool, str]:
        if self._active_total >= self.max_total:
            return False, "Voice capacity reached. Please use text mode or try again shortly."
        if self._per_ip[ip] >= self.max_per_ip:
            return False, "Too many concurrent voice sessions from your connection."
        self._active_total += 1
        self._per_ip[ip] += 1
        return True, ""

    def release(self, ip: str):
        if self._active_total > 0:
            self._active_total -= 1
        if self._per_ip.get(ip, 0) > 0:
            self._per_ip[ip] -= 1
            if self._per_ip[ip] == 0:
                del self._per_ip[ip]


from urllib.parse import urlparse

_ALLOWED_LINK_HOSTS = {
    "pradeepselladurai.me",
    "www.pradeepselladurai.me",
    "github.com",
    "www.github.com",
    "linkedin.com",
    "www.linkedin.com",
    "reddit.com",
    "www.reddit.com",
    "dev.to",
    "medium.com",
    "learn.microsoft.com",
    "www.credly.com",
    "credly.com",
}


def is_allowed_external_url(raw_url: str) -> bool:
    """Allow only safe relative portfolio paths or approved HTTPS hosts for LLM open_link."""
    url = (raw_url or "").strip()
    if not url or "\r" in url or "\n" in url:
        return False
    if url.startswith("/static/"):
        return ".." not in url
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    return host in _ALLOWED_LINK_HOSTS


rate_limiter = SlidingWindowRateLimiter()
