"""
Provider-agnostic LLM adapter.

Default provider: google-gemini (Flash family).
Supports swap to anthropic / openai via env vars without code changes.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

DEFAULT_PROVIDER = "gemini"
DEFAULT_MODEL_BY_PROVIDER = {
    "gemini": "gemini-2.0-flash",
    "anthropic": "claude-sonnet-4-6",
    "openai": "gpt-4o-mini",
}


class LLMError(RuntimeError):
    pass


class LLMClient:
    """Single entry point for LLM calls — `complete_json(system, user)` returns parsed JSON."""

    def __init__(self, provider: str | None = None, model: str | None = None):
        self.provider = (provider or os.getenv("LLM_PROVIDER") or DEFAULT_PROVIDER).lower()
        self.model = model or os.getenv("LLM_MODEL") or DEFAULT_MODEL_BY_PROVIDER.get(self.provider, "")
        self._init_client()

    def _init_client(self) -> None:
        if self.provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY", "")
            if not api_key:
                raise LLMError("GEMINI_API_KEY is not set")
            import google.generativeai as genai  # type: ignore
            genai.configure(api_key=api_key)
            self._genai = genai
            self._model_obj = genai.GenerativeModel(self.model)

        elif self.provider == "anthropic":
            api_key = os.getenv("ANTHROPIC_API_KEY", "")
            if not api_key:
                raise LLMError("ANTHROPIC_API_KEY is not set")
            from anthropic import Anthropic  # type: ignore
            self._anthropic = Anthropic(api_key=api_key)

        elif self.provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY", "")
            if not api_key:
                raise LLMError("OPENAI_API_KEY is not set")
            from openai import OpenAI  # type: ignore
            self._openai = OpenAI(api_key=api_key)

        else:
            raise LLMError(f"Unknown LLM_PROVIDER: {self.provider!r}")

    # ---------- Public API ----------

    def complete_json(self, system_prompt: str, user_message: str, attempts: int = 2) -> Any:
        """Call the model and parse the response as JSON. Retries once on parse failure."""
        last_err: Exception | None = None
        msg = user_message
        for attempt in range(attempts):
            try:
                raw = self._raw_complete(system_prompt, msg)
                return _parse_json(raw)
            except json.JSONDecodeError as e:
                last_err = e
                msg = user_message + "\n\nIMPORTANT: Return ONLY valid JSON. No prose, no markdown fences."
                continue
            except LLMError:
                raise
            except Exception as e:
                last_err = e
                break
        raise LLMError(f"LLM JSON call failed after {attempts} attempts: {last_err}")

    # ---------- Provider implementations ----------

    def _raw_complete(self, system_prompt: str, user_message: str) -> str:
        if self.provider == "gemini":
            response = self._model_obj.generate_content(
                [
                    {"role": "user", "parts": [system_prompt + "\n\n---\n\n" + user_message]},
                ],
                generation_config={
                    "response_mime_type": "application/json",
                    "temperature": 0.3,
                    "max_output_tokens": 8192,
                },
            )
            return getattr(response, "text", "") or ""

        if self.provider == "anthropic":
            resp = self._anthropic.messages.create(
                model=self.model,
                max_tokens=8192,
                system=[{
                    "type": "text",
                    "text": system_prompt,
                    "cache_control": {"type": "ephemeral"},
                }],
                messages=[{"role": "user", "content": user_message}],
            )
            return "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")

        if self.provider == "openai":
            resp = self._openai.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
                max_tokens=8192,
            )
            return resp.choices[0].message.content or ""

        raise LLMError(f"Unknown provider: {self.provider}")


# ---------- Helpers ----------

def _parse_json(text: str) -> Any:
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n?", "", text)
        text = re.sub(r"\n?```$", "", text)
    return json.loads(text)
