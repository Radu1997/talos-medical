"""Legacy Kimi compiler shim.

Kept for backward compatibility. The provider-generic compiler lives in
``onkorag.development.compiler``; this module pins ``provider='kimi'`` so the
``legacy`` preset can still call the Moonshot compiler explicitly.
"""
from .compiler import (
    DelegationError,
    normalize_stage,
    normalize_error_type,
    normalize_provider,
    normalize_finish_reason,
    STAGES,
    ERROR_TYPES,
    PROVIDERS,
    FINISH_REASONS,
    UNKNOWN,
)

MAX_TOKENS = 1500
MODEL = "kimi-k3.1-pro-highspeed"
ENDPOINT = "https://api.moonshot.ai/v1/chat/completions"


def compile_contract(task, spec, root, audit_path):
    from .compiler import compile_contract as _compile_contract
    return _compile_contract(task, spec, root, audit_path, provider="kimi")


__all__ = [
    "compile_contract", "DelegationError", "normalize_stage", "normalize_error_type",
    "normalize_provider", "normalize_finish_reason", "STAGES", "ERROR_TYPES",
    "PROVIDERS", "FINISH_REASONS", "UNKNOWN", "MAX_TOKENS", "MODEL", "ENDPOINT",
]
