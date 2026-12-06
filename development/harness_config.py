"""Resolve development-harness model/provider variables.

Single source of truth for the orchestrator, compiler and executor providers.
Resolution order per field: environment variable -> ``[harness.models]`` in
``config/local.toml`` -> built-in fallback (all DeepSeek).

A single ``preset`` switch reconfigures the whole harness in one flip:

* ``deepseek`` (default): orchestrator/compiler/executor = DeepSeek.
* ``legacy``:            orchestrator = external (ChatGPT handoff),
                         compiler = Kimi (Moonshot), executor = DeepSeek.

Set it via ``ONKORAG_HARNESS_PRESET`` or ``[harness.models] preset``. Per-role
``ONKORAG_<ROLE>_PROVIDER/MODEL/BASE_URL`` and ``DEEPSEEK_API_KEY`` /
``KIMI_API_KEY`` override the preset for a single role.
"""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

DEEPSEEK = "deepseek"
KIMI = "kimi"
EXTERNAL = "external"
LOCAL = "local"

# Preset name -> per-role provider defaults.
PRESETS = {
    DEEPSEEK: {"orchestrator": DEEPSEEK, "compiler": DEEPSEEK, "executor": DEEPSEEK},
    "legacy": {"orchestrator": EXTERNAL, "compiler": KIMI, "executor": DEEPSEEK},
}

# Provider metadata used as built-in fallback. Model/base_url may be overridden
# per role in [harness.models]; endpoint and key location are provider-fixed.
_PROVIDER_META = {
    DEEPSEEK: {
        "model": "deepseek-chat",
        "base_url": "https://api.deepseek.com/v1",
        "endpoint": "https://api.deepseek.com/v1/chat/completions",
        "key_section": "deepseek",
        "key_field": "api_key",
        "key_env": "DEEPSEEK_API_KEY",
        "host": "api.deepseek.com",
    },
    KIMI: {
        "model": "kimi-k3.1-pro-highspeed",
        "base_url": "https://api.moonshot.ai/v1",
        "endpoint": "https://api.moonshot.ai/v1/chat/completions",
        "key_section": "kimi",
        "key_field": "key",
        "key_env": "KIMI_API_KEY",
        "host": "api.moonshot.ai",
    },
}

ROLES = ("orchestrator", "compiler", "executor")


@dataclass(frozen=True)
class ProviderSpec:
    provider: str
    model: str
    base_url: str
    endpoint: str
    api_key: str
    host: str
    reasoning_effort: str = ""


@dataclass(frozen=True)
class HarnessModels:
    preset: str
    orchestrator: ProviderSpec
    compiler: ProviderSpec
    executor: ProviderSpec


def _config_file(root, config_path):
    if config_path:
        return Path(config_path)
    return Path(root) / "config" / "local.toml"


def _load(config_file: Path) -> dict:
    if not config_file.is_file():
        return {}
    with config_file.open("rb") as stream:
        return tomllib.load(stream)


def _models(root, config_path) -> dict:
    cfg = _load(_config_file(root, config_path))
    models = cfg.get("harness", {})
    models = models.get("models", {}) if isinstance(models, dict) else {}
    return models if isinstance(models, dict) else {}


def _preset(models: dict) -> str:
    preset = os.environ.get("ONKORAG_HARNESS_PRESET") or models.get("preset") or DEEPSEEK
    if preset not in PRESETS:
        raise ValueError("Unsupported harness preset: " + str(preset))
    return preset


def _env(upper: str, key: str, fallback):
    return os.environ.get(f"ONKORAG_{upper}_{key}") or fallback


def _provider_key(cfg: dict, provider: str) -> str:
    meta = _PROVIDER_META[provider]
    key = os.environ.get(meta["key_env"]) or cfg.get(meta["key_section"], {}).get(meta["key_field"])
    if not key or not isinstance(key, str):
        raise RuntimeError(f"missing {provider} key in config/local.toml")
    return key


def provider_spec(root, provider, config_path=None) -> ProviderSpec:
    """Resolve one provider's spec (built-in defaults + key), independent of preset."""
    if provider not in _PROVIDER_META:
        raise ValueError("Unsupported provider: " + str(provider))
    meta = _PROVIDER_META[provider]
    cfg = _load(_config_file(root, config_path))
    return ProviderSpec(
        provider, meta["model"], meta["base_url"], meta["endpoint"],
        _provider_key(cfg, provider), meta["host"],
    )


def _role_spec(root, cfg, models, role, provider) -> ProviderSpec:
    upper = role.upper()
    if provider in (EXTERNAL, LOCAL):
        return ProviderSpec(provider, "", "", "", "", "")
    if provider not in _PROVIDER_META:
        raise ValueError("Unsupported " + role + " provider: " + str(provider))
    meta = _PROVIDER_META[provider]
    model = _env(upper, "MODEL", None) or models.get(f"{role}_model") or meta["model"]
    base_url = _env(upper, "BASE_URL", None) or models.get(f"{role}_base_url") or meta["base_url"]
    reasoning_effort = _env(upper, "REASONING_EFFORT", None) or models.get(f"{role}_reasoning_effort") or ""
    api_key = _provider_key(cfg, provider)
    return ProviderSpec(provider, model, base_url, meta["endpoint"], api_key, meta["host"], reasoning_effort)


def resolve(root, config_path=None) -> HarnessModels:
    """Resolve all three roles from the active preset plus per-role overrides."""
    root = Path(root)
    cfg = _load(_config_file(root, config_path))
    models = _models(root, config_path)
    preset = _preset(models)
    defaults = PRESETS[preset]
    specs = {}
    for role in ROLES:
        upper = role.upper()
        provider = _env(upper, "PROVIDER", None) or models.get(f"{role}_provider") or defaults[role]
        specs[role] = _role_spec(root, cfg, models, role, provider)
    return HarnessModels(preset, specs["orchestrator"], specs["compiler"], specs["executor"])


def orchestrator_mode(root, config_path=None) -> str:
    """Return the orchestrator provider name without resolving its API key."""
    models = _models(root, config_path)
    preset = _preset(models)
    provider = _env("ORCHESTRATOR", "PROVIDER", None) or models.get("orchestrator_provider") or PRESETS[preset]["orchestrator"]
    if provider not in (DEEPSEEK, KIMI, EXTERNAL, LOCAL):
        raise ValueError("Unsupported orchestrator provider: " + str(provider))
    return provider


def compiler_provider(root, config_path=None) -> str:
    """Return the compiler provider name without resolving its API key."""
    models = _models(root, config_path)
    preset = _preset(models)
    provider = _env("COMPILER", "PROVIDER", None) or models.get("compiler_provider") or PRESETS[preset]["compiler"]
    if provider not in _PROVIDER_META:
        raise ValueError("Unsupported compiler provider: " + str(provider))
    return provider
