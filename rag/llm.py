"""LLM clients. Production: on-prem vLLM (OpenAI-compatible). Tests/demo: extractive MockLLM."""

from __future__ import annotations

import json
import time
import math
import re
from typing import Protocol

from onkorag.privacy.egress import EgressPolicy
from onkorag.integrations.http import post_json, ProviderError

RETRYABLE_STATUS = {429, 500, 502, 503, 504}
NON_RETRYABLE_CODES = {"insufficient_quota", "billing_hard_limit_reached", "gpu_out_of_memory", "tls_error"}
RETRYABLE_TRANSPORT_CODES = {
    "connect_timeout",
    "read_timeout",
    "connection_reset",
    "dns_error",
    "connection_error",
}


def _is_retryable(exc: ProviderError) -> bool:
    """Retry transient transport failures (timeouts/resets/DNS) and retryable HTTP
    5xx/429; quota, billing, OOM and TLS errors are terminal."""
    if exc.code in NON_RETRYABLE_CODES:
        return False
    if exc.status is not None:
        return exc.status in RETRYABLE_STATUS
    return exc.code in RETRYABLE_TRANSPORT_CODES


class LLM(Protocol):
    def complete_json(self, system: str, user: str) -> dict: ...


class OpenAICompatibleLLM:
    def __init__(
        self,
        base_url: str,
        model: str,
        egress: EgressPolicy,
        temperature: float = 0.0,
        timeout: float = 120.0,
        api_key: str = "",
        *,
        min_interval_seconds: float = 0.0,
        max_tokens: int = 2048,
        chat_template_kwargs: dict | None = None,
        reasoning_effort: str | None = None,
    ):
        egress.check(base_url)
        self.url = base_url.rstrip("/") + "/chat/completions"
        self.model, self.temperature, self.timeout = model, temperature, timeout
        self._api_key, self.egress = api_key, egress
        if not math.isfinite(min_interval_seconds) or min_interval_seconds < 0 or max_tokens < 1:
            raise ValueError("Invalid LLM pacing or output budget")
        self.min_interval_seconds, self.max_tokens = min_interval_seconds, max_tokens
        if chat_template_kwargs is not None and not isinstance(chat_template_kwargs, dict):
            raise ValueError("chat_template_kwargs must be a table")
        self.chat_template_kwargs = dict(chat_template_kwargs or {})
        self.reasoning_effort = reasoning_effort
        self._last_request = None
        self.last_usage = None

    def _request(self, system: str, user: str, *, json_mode: bool) -> dict:
        if self._last_request is not None:
            delay = self.min_interval_seconds - (time.monotonic() - self._last_request)
            if delay > 0:
                time.sleep(delay)
        self._last_request = time.monotonic()
        payload = {
            "model": self.model,
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        if self.chat_template_kwargs:
            payload["chat_template_kwargs"] = self.chat_template_kwargs
        if self.reasoning_effort:
            payload["reasoning_effort"] = self.reasoning_effort
        attempts = getattr(self, "transport_attempts", 3)
        for attempt in range(attempts):
            try:
                data = post_json(self.url, payload, self._api_key, self.timeout, self.egress)
                break
            except ProviderError as exc:
                delay = exc.retry_after if exc.retry_after is not None else 2 * (2**attempt)
                if not _is_retryable(exc) or attempt == attempts - 1 or delay > 60:
                    raise
                time.sleep(max(delay, self.min_interval_seconds))
                self._last_request = time.monotonic()
        self.last_usage = data.get('usage') if isinstance(data, dict) else None
        return data

    def complete_json(self, system: str, user: str) -> dict:
        data = self._request(system, user, json_mode=True)
        try:
            if data["choices"][0].get("finish_reason") == "length":
                raise ProviderError("Structured answer exceeded output budget", code="truncated_completion")
            message = data["choices"][0]["message"]
            if message.get("refusal"):
                raise ProviderError("Provider refused structured request", code="refusal")
            content = message["content"]
            try:
                result = json.loads(content)
            except json.JSONDecodeError:
                # Some chat templates duplicate quotes around keys (e.g. `{""text": ...}`).
                # Repair only that narrow key-token defect; never guess at missing values/brackets.
                repaired = re.sub(r'"{2,}([A-Za-z_][A-Za-z0-9_]*)"+\s*:', r'"\1":', content)
                if repaired == content:
                    raise
                result = json.loads(repaired)
            if not isinstance(result, dict):
                raise ValueError("expected object")
            return result
        except (KeyError, IndexError, TypeError, ValueError):
            raise ProviderError(
                "LLM returned no usable JSON object (malformed output or refusal)",
                code="invalid_json_completion",
            ) from None

    def complete_text(self, system: str, user: str) -> str:
        data = self._request(system, user, json_mode=False)
        try:
            choice = data['choices'][0]
            message = choice['message']
            if choice.get('finish_reason') == 'length':
                raise ProviderError('Plain-text answer exceeded output budget', code='truncated_completion')
            if message.get('refusal'):
                raise ProviderError('Provider refused the request', code='refusal')
            text = message.get('content')
            if not isinstance(text, str) or not text.strip():
                raise ProviderError('Provider returned empty text', code='empty_completion')
            return text.strip()
        except (KeyError, IndexError, TypeError):
            raise ProviderError(
                'Provider response envelope is invalid', code='invalid_response_envelope'
            ) from None


class MockLLM:
    """Deterministic extractive 'generator': one claim per retrieved chunk (first sentence),
    plus optional injected unsupported claims to exercise the conformal claim filter."""

    def __init__(self, hallucinate: list[str] | None = None):
        self.hallucinate = hallucinate or []

    def complete_json(self, system: str, user: str) -> dict:
        payload = json.loads(user.split("### DATA\n", 1)[1])
        options = []
        for opt in payload["candidates"]:
            claims = [
                {"text": ch["text"].split("] ", 1)[-1], "citations": [ch["id"]]} for ch in opt["evidence"]
            ]
            for h in self.hallucinate:
                cite = [opt["evidence"][0]["id"]] if opt["evidence"] else []
                claims.append({"text": h, "citations": cite})
            options.append({"therapy": opt["therapy"], "claims": claims})
        return {"options": options}
