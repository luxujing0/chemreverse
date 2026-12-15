"""
Pluggable LLM client interface.
Uses Gemini REST API when GEMINI_API_KEY is configured, with graceful fallback.

Every call is metered.  When a per-student or a global budget is exhausted the
client returns the curated rule-based fallback instead of calling the API, so
abuse cannot run up API cost and the learning flow is never blocked.
"""
from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from typing import Optional

import httpx

from ..config import settings


class CallBudget:
    """In-process sliding-window call limiter (the app runs as a single instance)."""

    def __init__(self, per_key_per_minute: int, global_per_minute: int, global_per_day: int):
        self.per_key_per_minute = per_key_per_minute
        self.global_per_minute = global_per_minute
        self.global_per_day = global_per_day
        self._lock = threading.Lock()
        self._per_key: dict[str, deque[float]] = defaultdict(deque)
        self._global_minute: deque[float] = deque()
        self._global_day: deque[float] = deque()

    @staticmethod
    def _prune(q: deque[float], now: float, window: float) -> None:
        while q and now - q[0] >= window:
            q.popleft()

    def try_acquire(self, key: Optional[str], now: Optional[float] = None) -> bool:
        now = time.monotonic() if now is None else now
        with self._lock:
            self._prune(self._global_minute, now, 60.0)
            self._prune(self._global_day, now, 86400.0)
            if len(self._global_minute) >= self.global_per_minute:
                return False
            if len(self._global_day) >= self.global_per_day:
                return False
            q = None
            if key is not None:
                q = self._per_key[key]
                self._prune(q, now, 60.0)
                if len(q) >= self.per_key_per_minute:
                    return False
            self._global_minute.append(now)
            self._global_day.append(now)
            if q is not None:
                q.append(now)
            # Drop idle keys so the map cannot grow without bound.
            if len(self._per_key) > 5000:
                for k in [k for k, v in self._per_key.items() if not v]:
                    del self._per_key[k]
            return True


class LLMClient:
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = (api_key if api_key is not None else settings.GEMINI_API_KEY).strip()
        self.model = (model if model is not None else settings.GEMINI_MODEL).strip()
        self.budget = CallBudget(
            per_key_per_minute=settings.LLM_PER_STUDENT_PER_MINUTE,
            global_per_minute=settings.LLM_GLOBAL_PER_MINUTE,
            global_per_day=settings.LLM_GLOBAL_PER_DAY,
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_text: str,
        rate_key: Optional[str] = None,
    ) -> tuple[str, str]:
        """
        Returns (response_text, model_used).
        Falls back cleanly to fallback_text when API key is missing, the call budget is
        exhausted, or the Gemini call fails.
        """
        if not self.is_configured:
            return fallback_text, "pedagogical_rule_engine"
        if not self.budget.try_acquire(rate_key):
            return fallback_text, "pedagogical_rule_engine_rate_limited"

        # The key goes in a header, not the query string, so it never appears in URLs
        # that proxies, error messages or access logs may record.
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        headers = {"x-goog-api-key": self.api_key}
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.4,
                "maxOutputTokens": 900,
            },
        }
        try:
            with httpx.Client(timeout=18.0) as client:
                resp = client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                candidates = data.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    text = "".join(p.get("text", "") for p in parts).strip()
                    if text:
                        return text, self.model
        except Exception:
            # Never crash the learning flow on external API failure
            pass

        return fallback_text, "pedagogical_rule_engine_fallback"


llm_client = LLMClient()
