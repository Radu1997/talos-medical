"""Token-spend guard for the development harness.

Records per-call token usage (prompt + completion) with an estimated EUR cost and
warns when the rolling one-hour spend exceeds ``[harness.budget].eur_per_hour``
(default 1.0 EUR/hour). One event is appended per provider call to
``data/development-agent/token-budget.jsonl``.

A budget breach never raises: it returns a warning so a warning can never stall
work. The current status is exposed in the development snapshot for the UI.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

DEFAULT_LIMIT_EUR = 1.0
LOG_NAME = "token-budget.jsonl"
WINDOW_SECONDS = 3600.0

# EUR per 1M tokens: (input, output). Conservative default estimates; override
# per provider in [harness.budget.prices] if your contract differs.
DEFAULT_PRICES = {
    "deepseek": (0.25, 1.00),
    "kimi": (0.50, 2.00),
}


def _config(root) -> dict:
    path = Path(root) / "config" / "local.toml"
    if not path.is_file():
        return {}
    import tomllib
    with path.open("rb") as fh:
        data = tomllib.load(fh)
    budget = data.get("harness", {})
    budget = budget.get("budget", {}) if isinstance(budget, dict) else {}
    return budget if isinstance(budget, dict) else {}


def _limit(root) -> float:
    value = _config(root).get("eur_per_hour", DEFAULT_LIMIT_EUR)
    try:
        limit = float(value)
    except (TypeError, ValueError):
        return DEFAULT_LIMIT_EUR
    return limit if limit > 0 else DEFAULT_LIMIT_EUR


def _prices(root) -> dict:
    prices = dict(DEFAULT_PRICES)
    overrides = _config(root).get("prices", {})
    if isinstance(overrides, dict):
        for provider, pair in overrides.items():
            if isinstance(pair, (list, tuple)) and len(pair) == 2:
                try:
                    prices[str(provider)] = (float(pair[0]), float(pair[1]))
                except (TypeError, ValueError):
                    continue
    return prices


def cost_eur(provider: str, prompt_tokens: int, completion_tokens: int, prices: dict | None = None) -> float:
    input_price, output_price = (prices or DEFAULT_PRICES).get(provider, (0.0, 0.0))
    prompt_tokens = max(0, int(prompt_tokens or 0))
    completion_tokens = max(0, int(completion_tokens or 0))
    return (prompt_tokens * input_price + completion_tokens * output_price) / 1_000_000.0


def _log_path(root) -> Path:
    return Path(root) / "data/development-agent" / LOG_NAME


def record(root, provider: str, model: str | None, prompt_tokens: int, completion_tokens: int,
           at: float | None = None) -> dict:
    """Append one usage event and return it. Never raises on budget breach."""
    stamp = time.time() if at is None else float(at)
    event = {
        "at": stamp,
        "provider": provider,
        "model": model,
        "prompt_tokens": max(0, int(prompt_tokens or 0)),
        "completion_tokens": max(0, int(completion_tokens or 0)),
        "cost_eur": round(cost_eur(provider, prompt_tokens, completion_tokens, _prices(root)), 6),
    }
    path = _log_path(root)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(event, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass
    return event


def _read_events(root) -> list[dict]:
    path = _log_path(root)
    if not path.is_file():
        return []
    events = []
    try:
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except (ValueError, TypeError):
                    continue
                if isinstance(row, dict) and isinstance(row.get("at"), (int, float)):
                    events.append(row)
    except OSError:
        return []
    return events


def hourly_spend(root, now: float | None = None) -> float:
    cutoff = (time.time() if now is None else float(now)) - WINDOW_SECONDS
    total = 0.0
    for row in _read_events(root):
        if row["at"] >= cutoff:
            try:
                total += float(row.get("cost_eur", 0.0))
            except (TypeError, ValueError):
                continue
    return total


def hourly_tokens(root, now: float | None = None) -> int:
    cutoff = (time.time() if now is None else float(now)) - WINDOW_SECONDS
    total = 0
    for row in _read_events(root):
        if row["at"] >= cutoff:
            total += int(row.get("prompt_tokens", 0) or 0) + int(row.get("completion_tokens", 0) or 0)
    return total


def check(root, now: float | None = None) -> dict:
    """Return the current budget status and a warning message when exceeded."""
    limit = _limit(root)
    spend = hourly_spend(root, now)
    exceeded = spend > limit
    message = None
    if exceeded:
        message = (
            f"Token spend {spend:.3f} EUR/hour exceeds the {limit:.2f} EUR/hour budget. "
            f"Slowing/stopping delegation would keep cost bounded."
        )
    return {
        "window_seconds": WINDOW_SECONDS,
        "spend_eur": round(spend, 6),
        "limit_eur": limit,
        "exceeded": exceeded,
        "tokens": hourly_tokens(root, now),
        "message": message,
    }


def snapshot(root, now: float | None = None) -> dict:
    return check(root, now)


__all__ = [
    "DEFAULT_LIMIT_EUR", "WINDOW_SECONDS", "DEFAULT_PRICES", "cost_eur",
    "record", "hourly_spend", "hourly_tokens", "check", "snapshot",
]
