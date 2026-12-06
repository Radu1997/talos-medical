"""Attach verified variant-index references to Talos specialist artifacts.

The index is optional: when it is unreachable, or integration is disabled in
``config/local.toml`` (``[variant_index] attach_evidence = false``), artifacts are
returned unchanged. A failure opens a 5-minute circuit breaker so a missing index
never stalls the harness, and successful lookups are cached for a minute.

Only read-only evidence is attached: the sorted list of Elasticsearch document ids
(``case|gene|hgvs``) whose labels were derived from the canonical CDS and externally
verified. No clinical claim is derived here.
"""
from __future__ import annotations

import time
import tomllib
from pathlib import Path

from onkorag.integrations import variant_index

ROOT = Path(__file__).resolve().parents[2]
CACHE_SECONDS = 60.0
BREAKER_SECONDS = 300.0

_CACHE = {}
_UNHEALTHY_UNTIL = 0.0


def _config(root=None):
    root = Path(root) if root is not None else ROOT
    path = root / 'config' / 'local.toml'
    if not path.is_file():
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return {}
    value = data.get('variant_index')
    return value if isinstance(value, dict) else {}


def enabled(root=None):
    """Integration is on unless explicitly disabled."""
    return _config(root).get('attach_evidence', True) is not False


def reset():
    """Clear the cache and circuit breaker (tests)."""
    global _UNHEALTHY_UNTIL
    _CACHE.clear()
    _UNHEALTHY_UNTIL = 0.0


def case_evidence(case_id, settings=None):
    """Sorted unique variant document ids for one case ([] when unavailable)."""
    global _UNHEALTHY_UNTIL
    if not isinstance(case_id, str) or not case_id.strip():
        return []
    case_id = case_id.strip()
    now = time.time()
    cached = _CACHE.get(case_id)
    if cached and cached[1] > now:
        return list(cached[0])
    if now < _UNHEALTHY_UNTIL:
        return []
    base = settings or variant_index.load_settings()
    quick = dict(base, timeout=min(float(base.get('timeout', 8)), 3.0))
    try:
        documents = variant_index.case_variants(quick, case_id=case_id)
    except RuntimeError:
        _UNHEALTHY_UNTIL = now + BREAKER_SECONDS
        return []
    refs = sorted({document['doc_id'] for document in documents
                   if isinstance(document.get('doc_id'), str) and document['doc_id'].strip()})
    _CACHE[case_id] = (refs, now + CACHE_SECONDS)
    return refs


def attach(payload, case_id=None, settings=None):
    """Return a new payload with ``evidence_refs`` when the case resolves, else the input."""
    if not isinstance(payload, dict) or not enabled():
        return payload
    identifier = case_id if isinstance(case_id, str) and case_id.strip() else payload.get('case_id')
    refs = case_evidence(identifier, settings)
    if not refs or payload.get('evidence_refs') == refs:
        return payload
    enriched = dict(payload)
    enriched['evidence_refs'] = refs
    return enriched
