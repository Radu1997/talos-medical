"""Reviewed runtime adapter: content-addressed Boltz/AlphaGenome fold execution.

This is the single reviewed boundary between the pure planning/dispatch functions
(``fold_progress.py``, ``fold_dispatch.py``) and the real GPU service. It implements
the ``adapter.get(cache_key, item)`` contract consumed by ``dispatch_pending_folds``
and caches results by content address so completed folds are never re-run.

The actual service call is an injectable ``runner`` callable. In production it is
wired to the reviewed Boltz runtime (``onkorag.integrations.remote_boltz.predict`` or
the local fold handler); without a runner it fails closed to ``unavailable``.
"""
from __future__ import annotations

import json
from pathlib import Path


class FoldRuntimeAdapter:
    def __init__(self, cache_root, runner=None):
        self.cache_root = Path(cache_root)
        self.cache_root.mkdir(parents=True, exist_ok=True)
        self.index_path = self.cache_root / "fold-index.json"
        self.runner = runner or self._no_runtime

    # -- cache index -----------------------------------------------------
    def _load_index(self) -> dict:
        if not self.index_path.exists():
            return {}
        try:
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _save_index(self, index: dict) -> None:
        tmp = self.index_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(index, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.index_path)

    def _artifact_path(self, key: str) -> Path:
        return self.cache_root / (key + ".json")

    # -- adapter.get contract -------------------------------------------
    def get(self, cache_key, item):
        if not isinstance(cache_key, str) or len(cache_key) != 64:
            return {"status": "unavailable", "cache_key": cache_key,
                    "reason": "invalid cache key", "cached": False}
        path = self._artifact_path(cache_key)
        entry = self._load_index().get(cache_key)
        if entry and entry.get("status") == "completed" and path.exists():
            try:
                result = json.loads(path.read_text(encoding="utf-8"))
                result["cached"] = True
                return result
            except (OSError, ValueError):
                pass
        try:
            result = self.runner(cache_key, item)
        except Exception as exc:
            return {"status": "unavailable", "cache_key": cache_key,
                    "reason": type(exc).__name__, "cached": False}
        result = dict(result or {})
        result.setdefault("cache_key", cache_key)
        result["cached"] = False
        if result.get("status") == "completed":
            try:
                path.write_text(json.dumps(result, sort_keys=True, ensure_ascii=False), encoding="utf-8")
                index = self._load_index()
                index[cache_key] = {"status": "completed"}
                self._save_index(index)
            except OSError:
                pass
        return result

    def _no_runtime(self, cache_key, item):
        return {"status": "unavailable", "cache_key": cache_key,
                "reason": "no fold runtime configured", "cached": False}
