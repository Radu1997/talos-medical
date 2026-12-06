"""Compile orchestrator-approved subgoals into implementation contracts.

Provider is resolved per call from the harness configuration (default DeepSeek).
A single flip in ``config/local.toml`` ``[harness.models] preset`` (or the
``ONKORAG_HARNESS_PRESET`` environment variable) switches the compiler back to
Kimi via the ``legacy`` preset. The contract never contains implementation source.
"""
import hashlib
import json
from pathlib import Path
from typing import Any

import requests

from .harness_config import resolve, provider_spec

# Reasoning models spend most of the budget on hidden reasoning before emitting
# content. 4096 was exhausted (usage 1036/4096) leaving `response:empty_content`;
# the executor needed ~11.8k total for a comparable contract, so allow headroom.
MAX_TOKENS = 16384
TIMEOUT = 300
MODEL = "deepseek-chat"
ENDPOINT = "https://api.deepseek.com/v1/chat/completions"

STAGES = frozenset({"config", "request", "response", "compiler_request", "kimi_request", "http", "deepseek_response"})
ERROR_TYPES = frozenset({
    "HTTPError", "ConnectionError", "Timeout", "RequestException", "JSONDecodeError",
    "KeyError", "IndexError", "TypeError", "ValueError", "RuntimeError", "OSError",
    "missing_content", "truncated", "empty_content", "invalid_draft", "length",
    "FileNotFoundError", "PermissionError", "UnicodeDecodeError", "TOMLDecodeError",
})
PROVIDERS = frozenset({"deepseek", "kimi"})
FINISH_REASONS = frozenset({"stop", "length", "content_filter", "tool_calls", "function_call", "null"})
UNKNOWN = "unknown"

_AUDIT_NAMES = ("compiler-prompts.jsonl", "compiler-events.jsonl", "compiler-outputs.jsonl")


def normalize_stage(value: Any) -> str:
    return value if isinstance(value, str) and value in STAGES else UNKNOWN


def normalize_error_type(value: Any) -> str:
    return value if isinstance(value, str) and value in ERROR_TYPES else UNKNOWN


def normalize_provider(value: Any) -> str | None:
    if value is None:
        return None
    return value if isinstance(value, str) and value in PROVIDERS else UNKNOWN


def normalize_finish_reason(value: Any) -> str | None:
    if value is None:
        return None
    return value if isinstance(value, str) and value in FINISH_REASONS else UNKNOWN


class DelegationError(RuntimeError):
    """Bounded, sanitized structured failure for a delegation stage."""

    def __init__(self, stage: str, error_type: str, provider: str | None = None,
                 finish_reason: str | None = None, retryable: bool = False) -> None:
        self.stage = normalize_stage(stage)
        self.error_type = normalize_error_type(error_type)
        self.provider = normalize_provider(provider)
        self.finish_reason = normalize_finish_reason(finish_reason)
        self.retryable = bool(retryable)
        super().__init__(self.stage + ":" + self.error_type)

    def as_dict(self) -> dict[str, Any]:
        return {
            "stage": self.stage,
            "error_type": self.error_type,
            "provider": self.provider,
            "finish_reason": self.finish_reason,
            "retryable": self.retryable,
        }


def _safe_usage(data: Any) -> dict[str, int]:
    usage = data.get("usage") if isinstance(data, dict) else None
    out: dict[str, int] = {}
    if isinstance(usage, dict):
        for key in ("prompt_tokens", "completion_tokens", "total_tokens"):
            value = usage.get(key)
            if isinstance(value, int) and not isinstance(value, bool):
                out[key] = value
    return out


def _append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def _append_event(audit_path: Path, record: dict[str, Any]) -> None:
    try:
        _append_jsonl(audit_path.with_name(_AUDIT_NAMES[1]), record)
    except OSError:
        pass


def _digest(model: str, messages: list[dict[str, str]]) -> str:
    payload = json.dumps({"model": model, "messages": messages}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _read_cached(audit_path: Path, digest: str) -> str | None:
    outputs_path = audit_path.with_name(_AUDIT_NAMES[2])
    if not outputs_path.exists():
        return None
    with outputs_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if record.get("digest") == digest and isinstance(record.get("text"), str) and record["text"].strip():
                return record["text"]
    return None


def _spec(root: Path, provider: str | None):
    if provider is None:
        return resolve(root).compiler
    return provider_spec(root, provider)


def compile_contract(task: str, spec: str, root: Path, audit_path: Path, provider: str | None = None) -> str:
    try:
        resolved = _spec(Path(root), provider)
    except Exception as exc:
        _append_event(audit_path, {"task": task, "digest": "", "model": None,
                                   "stage": "config", "status": "failure",
                                   "error_type": normalize_error_type(type(exc).__name__)})
        raise DelegationError("config", type(exc).__name__, provider=provider, retryable=False) from None

    model = resolved.model
    endpoint = resolved.endpoint
    key = resolved.api_key
    resolved_provider = resolved.provider

    prompt = (
        "Produce a concise implementation CONTRACT for the following task and spec. "
        "Respond with contract text only: no implementation source, no code blocks, no classes. "
        "Do not invent helper calls or broader interfaces than the spec permits. "
        "Never include implementation source or source code in the contract. "
        "The contract will guide a separate DeepSeek call that must return complete replacement "
        "source as JSON under the actual supplied task spec. State that the implementation must "
        "use no classes, no decorators, no lambda, no getattr, no eval, no exec, no IO, no "
        "dynamic imports, no magic attributes and no yield; only spec-permitted imports and "
        "top-level helpers.\n\n"
        f"TASK:\n{task}\n\nSPEC:\n{spec}"
    )
    messages = [{"role": "user", "content": prompt}]
    digest = _digest(model, messages)

    cached = _read_cached(audit_path, digest)
    if cached is not None:
        return cached

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": MAX_TOKENS,
        "stop": "\n\n###END###",
    }
    if resolved.reasoning_effort:
        body["reasoning_effort"] = resolved.reasoning_effort

    _append_jsonl(
        audit_path.with_name(_AUDIT_NAMES[0]),
        {"task": task, "model": model, "provider": resolved_provider, "messages": messages,
         "at": _now_iso(), "digest": digest},
    )

    try:
        resp = requests.post(endpoint, headers=headers, json=body, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except Exception as exc:
        _append_event(audit_path, {"task": task, "digest": digest, "model": model,
                                   "provider": resolved_provider, "stage": "request",
                                   "status": "failure",
                                   "error_type": normalize_error_type(type(exc).__name__)})
        raise DelegationError("request", type(exc).__name__, provider=resolved_provider, retryable=True) from None

    usage = _safe_usage(data)
    try:
        choice = data["choices"][0]
        raw_finish_reason = choice.get("finish_reason")
        content = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        _append_event(audit_path, {"task": task, "digest": digest, "model": model,
                                   "provider": resolved_provider, "stage": "response",
                                   "status": "failure",
                                   "error_type": "missing_content", "usage": usage})
        raise DelegationError("response", "missing_content", provider=resolved_provider, retryable=False) from None

    finish_reason = normalize_finish_reason(raw_finish_reason)

    if not isinstance(content, str) or not content.strip():
        _append_event(audit_path, {"task": task, "digest": digest, "model": model,
                                   "provider": resolved_provider, "stage": "response",
                                   "status": "failure",
                                   "error_type": "empty_content", "usage": usage})
        raise DelegationError("response", "empty_content", provider=resolved_provider, retryable=False) from None

    if finish_reason != "stop":
        _append_event(audit_path, {"task": task, "digest": digest, "model": model,
                                   "provider": resolved_provider, "stage": "response",
                                   "status": "failure",
                                   "error_type": "truncated", "truncated": True,
                                   "finish_reason": finish_reason,
                                   "usage": usage})
        raise DelegationError("response", "truncated", provider=resolved_provider,
                              finish_reason=finish_reason,
                              retryable=False)

    _append_jsonl(
        audit_path.with_name(_AUDIT_NAMES[2]),
        {"task": task, "digest": digest, "text": content, "model": model,
         "provider": resolved_provider, "at": _now_iso()},
    )
    _append_event(audit_path, {"task": task, "digest": digest, "model": model,
                               "provider": resolved_provider, "stage": "response",
                               "status": "success",
                               "finish_reason": finish_reason, "usage": usage})

    try:
        from . import token_budget
        token_budget.record(Path(root), resolved_provider, model,
                            usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))
        warning = token_budget.check(Path(root))
        if warning.get("exceeded"):
            print("=== TOKEN BUDGET WARNING ===", warning.get("message"), flush=True)
    except Exception:
        pass
    return content


def _now_iso() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()
