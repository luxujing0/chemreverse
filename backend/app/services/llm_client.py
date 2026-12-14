"""
Pluggable LLM client interface.
Uses Gemini REST API when GEMINI_API_KEY is configured, with graceful fallback.
"""
from __future__ import annotations

from typing import Optional
import httpx

from ..config import settings


class LLMClient:
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = (api_key if api_key is not None else settings.GEMINI_API_KEY).strip()
        self.model = (model if model is not None else settings.GEMINI_MODEL).strip()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, system_prompt: str, user_prompt: str, fallback_text: str) -> tuple[str, str]:
        """
        Returns (response_text, model_used).
        Falls back cleanly to fallback_text when API key is missing or Gemini call fails.
        """
        if not self.is_configured:
            return fallback_text, "pedagogical_rule_engine"

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model}:generateContent?key={self.api_key}"
        )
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
                resp = client.post(url, json=payload)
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
