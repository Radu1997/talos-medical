"""Reviewed Boltz runner wiring for FoldRuntimeAdapter.

This is the production ``runner`` passed to ``FoldRuntimeAdapter``. It delegates the
actual fold to the ephemeral Vultr GPU runtime (``remote_boltz.predict``), which
auto-provisions the instance via ``vultr_boltz_lifecycle.runtime_lease`` and sets the
root password from ``[vultr] instance_password``.

The pending ``item`` is a genomic variant. To fold a mutant protein the runner must
first resolve the protein-level substitution via the reviewed ``VariantStructureAdapter``
and ``build_mutant_fold_request``, then serialize a Boltz input. That mapping/serialization
is supplied by the caller as ``serialize``; without it the runner fails closed.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

from onkorag.integrations import remote_boltz


def boltz_runner(cache_key, item, config_path="config/local.toml", serialize=None, timeout=7200):
    """Run one Boltz fold. `serialize(item)` must return a path to a Boltz input file."""
    if serialize is None:
        return {"status": "unavailable", "cache_key": cache_key,
                "reason": "boltz input serializer not configured", "cached": False}
    input_path = serialize(item)
    if not input_path or not Path(input_path).is_file():
        return {"status": "unavailable", "cache_key": cache_key,
                "reason": "boltz input not available", "cached": False}
    os.environ.setdefault("ONKORAG_REMOTE_BOLTZ_CONFIG", str(Path(config_path).resolve()))
    with tempfile.TemporaryDirectory() as out_dir:
        return remote_boltz.predict(input_path, out_dir, timeout=timeout)
