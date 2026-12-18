"""Brake on guessing codes (2026-12-18).

Only *failed* attempts are counted, per client IP and per kind of code: a whole class
behind one school IP can still join at once, while someone trying join codes (or
recovery codes, or teacher keys) one after another is stopped after ``MAX_FAILURES``
misses in ``WINDOW_SECONDS``.

State lives in process memory.  That suits the single Render instance this app runs
on; with several workers each keeps its own count, so the effective limit is per worker.
"""
from __future__ import annotations

import os
import threading
import time
from collections import defaultdict, deque

from fastapi import HTTPException, Request

WINDOW_SECONDS = int(os.getenv("CODE_FAILURE_WINDOW_SECONDS", "600"))
MAX_FAILURES = int(os.getenv("CODE_FAILURE_LIMIT", "20"))
# How many X-Forwarded-For entries, counted from the right, were added by proxies we
# trust.  Render appends the address it saw to whatever the client sent, so the last
# entry is the one to use (1).  Set 0 to ignore the header (direct exposure, or local).
TRUSTED_PROXY_HOPS = int(os.getenv("TRUSTED_PROXY_HOPS", "1"))

_lock = threading.Lock()
_failures: dict[tuple[str, str], deque] = defaultdict(deque)


def client_ip(request: Request) -> str:
    # Entries left of the trusted hops can be written by the client, so they are ignored.
    fwd = request.headers.get("x-forwarded-for")
    if fwd and TRUSTED_PROXY_HOPS > 0:
        parts = [p.strip() for p in fwd.split(",") if p.strip()]
        if len(parts) >= TRUSTED_PROXY_HOPS:
            return parts[-TRUSTED_PROXY_HOPS]
    return request.client.host if request.client else "unknown"


def _prune(q: deque, now: float) -> None:
    while q and now - q[0] > WINDOW_SECONDS:
        q.popleft()


def check(request: Request, kind: str) -> None:
    """Raise 429 when this IP has already failed too often for ``kind``."""
    key = (kind, client_ip(request))
    now = time.monotonic()
    with _lock:
        q = _failures.get(key)
        if q is None:
            return
        _prune(q, now)
        if len(q) >= MAX_FAILURES:
            wait = int(WINDOW_SECONDS - (now - q[0])) + 1
            raise HTTPException(
                status_code=429,
                detail=f"尝试次数过多，请 {max(1, wait // 60)} 分钟后再试",
                headers={"Retry-After": str(wait)},
            )
        if not q:
            del _failures[key]


def record_failure(request: Request, kind: str) -> None:
    key = (kind, client_ip(request))
    now = time.monotonic()
    with _lock:
        q = _failures[key]
        _prune(q, now)
        q.append(now)


def reset() -> None:
    with _lock:
        _failures.clear()
