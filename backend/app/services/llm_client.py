"""
Pluggable LLM client interface.
Uses Gemini REST and explicitly configured OpenAI-compatible chat endpoints.

Every call is metered.  When a per-student or a global budget is exhausted the
client returns the curated rule-based fallback instead of calling the API, so
abuse cannot run up API cost and the learning flow is never blocked.
"""
from __future__ import annotations

import re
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
    # TutorConversation.model_used is 64 characters including the optional
    # "+spoiler_guard" suffix. Only shorten the stored label, never the API ID.
    MODEL_LABEL_LIMIT = 64 - len("+spoiler_guard")

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        openai_api_key: Optional[str] = None,
        openai_base_url: Optional[str] = None,
        openai_model: Optional[str] = None,
    ):
        self.api_key = (api_key if api_key is not None else settings.GEMINI_API_KEY).strip()
        self.model = (model if model is not None else settings.GEMINI_MODEL).strip().removeprefix("models/")
        self.openai_api_key = (
            openai_api_key if openai_api_key is not None else settings.OPENAI_API_KEY
        ).strip()
        self.openai_base_url = (
            openai_base_url if openai_base_url is not None else settings.OPENAI_BASE_URL
        ).strip().rstrip("/")
        self.openai_model = (
            openai_model if openai_model is not None else settings.OPENAI_MODEL
        ).strip()
        self.budget = CallBudget(
            per_key_per_minute=settings.LLM_PER_STUDENT_PER_MINUTE,
            global_per_minute=settings.LLM_GLOBAL_PER_MINUTE,
            global_per_day=settings.LLM_GLOBAL_PER_DAY,
        )

    @property
    def is_configured(self) -> bool:
        """Legacy credential-presence flag. Use provider for actual routing."""
        return bool(self.api_key or self.openai_api_key)

    def _contains_secret(self, value: str) -> bool:
        # Reject a pasted credential in public metadata or an echoed auth header.
        return any(key and key in value for key in (self.api_key, self.openai_api_key))

    @property
    def gemini_ready(self) -> bool:
        return bool(
            self.api_key and re.fullmatch(r"[A-Za-z0-9_.-]+", self.model)
            and not self._contains_secret(self.model)
        )

    @property
    def compat_ready(self) -> bool:
        if not self.openai_api_key or not self.openai_model or not self.openai_base_url:
            return False
        try:
            url = httpx.URL(self.openai_base_url)
        except httpx.InvalidURL:
            return False
        # A configured endpoint may point to a local development server.
        secure = url.scheme == "https" or (
            url.scheme == "http" and url.host in {"localhost", "127.0.0.1", "::1"}
        )
        return bool(
            secure and url.host and not url.userinfo and not url.query and not url.fragment
            and not self._contains_secret(self.openai_model)
            and not self._contains_secret(self.openai_base_url)
        )

    @property
    def provider(self) -> str:
        """First configured route, without spending tokens on a health probe."""
        if self.gemini_ready:
            return "gemini"
        if self.compat_ready:
            return "openai_compatible"
        return "pedagogical_rule_engine"

    def _call_openai_compat(self, system_prompt: str, user_prompt: str) -> Optional[tuple[str, str]]:
        url = f"{self.openai_base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.openai_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.openai_model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": 0.4,
            "max_tokens": 900,
        }
        try:
            with httpx.Client(timeout=22.0) as client:
                resp = client.post(url, json=payload, headers=headers)
                resp.raise_for_status()
                data = resp.json()
                choices = data.get("choices", [])
                if choices:
                    text = (choices[0].get("message", {}).get("content") or "").strip()
                    if text and not self._contains_secret(text):
                        return text, self.openai_model[:self.MODEL_LABEL_LIMIT]
        except Exception:
            pass
        return None

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_text: str,
        rate_key: Optional[str] = None,
    ) -> tuple[str, str]:
        """
        Returns (response_text, model_used).
        Try Gemini, then an explicitly configured compatible endpoint.
        Missing credentials, exhausted budgets and upstream errors use rules.
        """
        if self.provider == "pedagogical_rule_engine":
            return fallback_text, "pedagogical_rule_engine"

        if self.gemini_ready:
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
                        text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
                        if text and not self._contains_secret(text):
                            return text, self.model[:self.MODEL_LABEL_LIMIT]
            except Exception:
                # Fall through to OpenAI-compatible or rule-based fallback
                pass

        if self.compat_ready:
            # A failover request counts as a second upstream call.
            if not self.budget.try_acquire(rate_key):
                return fallback_text, "pedagogical_rule_engine_rate_limited"
            res = self._call_openai_compat(system_prompt, user_prompt)
            if res is not None:
                return res

        return fallback_text, "pedagogical_rule_engine_fallback"


llm_client = LLMClient()
