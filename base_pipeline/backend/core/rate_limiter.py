"""
Lightweight in-memory sliding-window rate limiter and WebSocket IP/global concurrency guard.
Designed for single-worker async FastAPI deployments without external Redis overhead.
"""

import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple
from fastapi import Request, WebSocket


def get_client_ip(conn: Request | WebSocket) -> str:
    """Resolve real client IP, honoring reverse-proxy headers (Caddy / Render / OCI)."""
    forwarded = conn.headers.get("x-forwarded-for")
    if forwarded:
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    real_ip = conn.headers.get("x-real-ip")
    if real_ip and real_ip.strip():
        return real_ip.strip()
    if conn.client and conn.client.host:
        return conn.client.host
    return "unknown"


class SlidingWindowRateLimiter:
    """Per-bucket sliding-window rate limiter (per-IP)."""

    def __init__(self):
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)

    def allow(self, bucket: str, ip: str, limit: int, window_seconds: float = 60.0) -> Tuple[bool, int]:
        if limit <= 0:
            return True, 0
        now = time.monotonic()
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


rate_limiter = SlidingWindowRateLimiter()
