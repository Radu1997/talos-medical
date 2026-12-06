"""Reviewed content-addressed study artifact store (SQLite + optional Elasticsearch).

Keyed by the pure ``study_cache_key`` digest so identical studies hit the store and
are never re-indexed. The Elasticsearch indexer is optional and injected; the store
itself is local SQLite and works without any external service.
"""
from __future__ import annotations

import json
import sqlite3
import time
from pathlib import Path


class StudyStore:
    def __init__(self, path, indexer=None):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.indexer = indexer
        self._init()

    def _init(self):
        with self._connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS studies ("
                "key TEXT PRIMARY KEY, artifact TEXT, created REAL)")

    def _connect(self):
        return sqlite3.connect(str(self.path), timeout=30)

    def get(self, key):
        if not isinstance(key, str) or len(key) != 64:
            raise ValueError("invalid study key")
        with self._connect() as conn:
            row = conn.execute("SELECT artifact FROM studies WHERE key=?", (key,)).fetchone()
        return None if row is None else json.loads(row[0])

    def put(self, key, artifact):
        """Store an artifact. Returns True if newly stored, False if already cached."""
        if not isinstance(key, str) or len(key) != 64:
            raise ValueError("invalid study key")
        body = json.dumps(artifact, sort_keys=True, ensure_ascii=False)
        with self._connect() as conn:
            cur = conn.execute("INSERT OR IGNORE INTO studies VALUES(?,?,?)",
                               (key, body, time.time()))
            inserted = cur.rowcount > 0
        if inserted and self.indexer is not None:
            try:
                self.indexer(key, artifact)
            except Exception:
                pass
        return inserted

    def snapshot(self):
        with self._connect() as conn:
            count = conn.execute("SELECT COUNT(*) FROM studies").fetchone()[0]
        return {"studies": count}
