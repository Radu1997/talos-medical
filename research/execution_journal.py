"""Durable, metadata-only execution journal for explicitly registered tools."""

import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path

TOOL_BOUNDARIES = {
    'validate_bundle': 'local_read_only',
    'patient_state': 'local_read_only',
    'rag_careplan': 'configured_external_inference',
}


class ExecutionJournal:
    def __init__(self, path):
        self.path = str(Path(path))
        with self._connect() as db:
            db.execute(
                'CREATE TABLE IF NOT EXISTS events (run_id TEXT NOT NULL, seq INTEGER PRIMARY KEY AUTOINCREMENT, tool TEXT NOT NULL, status TEXT NOT NULL, at REAL NOT NULL, detail TEXT NOT NULL)'
            )

    def _connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.execute('PRAGMA journal_mode=WAL')
        return db

    def event(self, run_id, tool, status, detail=None):
        if tool not in TOOL_BOUNDARIES or status not in {'started', 'completed', 'failed'}:
            raise ValueError('Unregistered tool or status')
        # Only fixed metadata: never write patient content, prompts, IDs, or exception messages.
        payload = {'boundary': TOOL_BOUNDARIES[tool]}
        if detail in {'ValueError', 'TypeError', 'RuntimeError', 'OtherError'}:
            payload['error_type'] = detail
        with self._connect() as db:
            db.execute(
                'INSERT INTO events (run_id,tool,status,at,detail) VALUES (?,?,?,?,?)',
                (run_id, tool, status, time.time(), json.dumps(payload)),
            )

    def run(self, run_id, tool, fn):
        self.event(run_id, tool, 'started')
        try:
            result = fn()
        except Exception as exc:
            name = type(exc).__name__
            self.event(
                run_id,
                tool,
                'failed',
                name if name in {'ValueError', 'TypeError', 'RuntimeError'} else 'OtherError',
            )
            raise
        self.event(run_id, tool, 'completed')
        return result

    def evaluate(self, run_id):
        with self._connect() as db:
            rows = db.execute(
                'SELECT tool,status FROM events WHERE run_id=? ORDER BY seq', (run_id,)
            ).fetchall()
        active = {}
        completed = 0
        failed = 0
        violations = 0
        for tool, status in rows:
            if status == 'started':
                active[tool] = active.get(tool, 0) + 1
            else:
                if not active.get(tool):
                    violations += 1
                else:
                    active[tool] -= 1
                completed += status == 'completed'
                failed += status == 'failed'
        return {
            'events': len(rows),
            'completed_steps': completed,
            'failed_steps': failed,
            'unfinished_steps': sum(active.values()),
            'ordering_violations': violations,
            'scope': 'Execution integrity only; not clinical quality or model accuracy.',
        }


def new_run_id():
    return uuid.uuid4().hex
