"""Durable single-patient job controller.

The caller chooses a private SQLite file. Results may contain sensitive health
information. An interrupted inference has an unknown external outcome and must
be explicitly released before a retry; calls are never claimed to be exactly-once.
"""

import hashlib
import hmac
import json
import sqlite3
import time
import uuid
from contextlib import contextmanager


class RunConflict(RuntimeError):
    pass


class CareplanHarness:
    def __init__(self, path, secret):
        if not isinstance(secret, bytes) or len(secret) < 32:
            raise ValueError('Harness secret must contain at least 32 bytes')
        self.path = str(path)
        self.secret = secret
        with self._db() as db:
            db.execute(
                'CREATE TABLE IF NOT EXISTS harness_runs (id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, status TEXT NOT NULL, attempt INTEGER NOT NULL, result TEXT, updated REAL NOT NULL)'
            )
            db.execute(
                'CREATE TABLE IF NOT EXISTS harness_events (seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, event TEXT NOT NULL, at REAL NOT NULL)'
            )

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('PRAGMA busy_timeout=30000')
            yield db
        finally:
            db.close()

    def fingerprint(self, inputs):
        data = json.dumps(
            inputs, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(',', ':')
        ).encode()
        return hmac.new(self.secret, data, hashlib.sha256).hexdigest()

    def _event(self, db, run_id, event):
        db.execute(
            'INSERT INTO harness_events (run_id,event,at) VALUES (?,?,?)', (run_id, event, time.time())
        )

    def run(self, inputs, worker, *, run_id=None):
        run_id = run_id or uuid.uuid4().hex
        if not isinstance(run_id, str) or not run_id or len(run_id) > 100:
            raise ValueError('Invalid run id')
        fingerprint = self.fingerprint(inputs)
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute(
                'SELECT fingerprint,status,result,attempt FROM harness_runs WHERE id=?', (run_id,)
            ).fetchone()
            if row:
                if not hmac.compare_digest(row[0], fingerprint):
                    db.execute('ROLLBACK')
                    raise RunConflict('Inputs or configuration changed for this run')
                if row[1] == 'completed':
                    db.execute('COMMIT')
                    return {'run_id': run_id, 'result': json.loads(row[2]), 'reused': True}
                if row[1] != 'retry_ready':
                    db.execute('ROLLBACK')
                    raise RunConflict('Run is ' + row[1] + '; explicit recovery is required before retry')
                attempt = row[3] + 1
                db.execute(
                    'UPDATE harness_runs SET status=?,attempt=?,updated=? WHERE id=?',
                    ('running', attempt, time.time(), run_id),
                )
            else:
                attempt = 1
                db.execute(
                    'INSERT INTO harness_runs VALUES (?,?,?,?,?,?)',
                    (run_id, fingerprint, 'running', 1, None, time.time()),
                )
            self._event(db, run_id, 'started')
            db.execute('COMMIT')
        try:
            result = worker()
            serialized = json.dumps(result, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        except Exception:
            with self._db() as db:
                db.execute('BEGIN IMMEDIATE')
                changed = db.execute(
                    "UPDATE harness_runs SET status='failed',updated=? WHERE id=? AND status='running' AND attempt=?",
                    (time.time(), run_id, attempt),
                ).rowcount
                if changed:
                    self._event(db, run_id, 'failed')
                db.execute('COMMIT')
            raise
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            changed = db.execute(
                "UPDATE harness_runs SET status='completed',result=?,updated=? WHERE id=? AND status='running' AND attempt=?",
                (serialized, time.time(), run_id, attempt),
            ).rowcount
            if changed != 1:
                db.execute('ROLLBACK')
                raise RunConflict('Run state changed during execution')
            self._event(db, run_id, 'completed')
            db.execute('COMMIT')
        return {'run_id': run_id, 'result': result, 'reused': False}

    def release_for_retry(self, run_id, inputs, *, acknowledge_unknown_external_outcome=False):
        if not acknowledge_unknown_external_outcome:
            raise ValueError('Explicit acknowledgement required; ensure the previous worker has stopped')
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT fingerprint FROM harness_runs WHERE id=?', (run_id,)).fetchone()
            if row is None or not hmac.compare_digest(row[0], self.fingerprint(inputs)):
                db.execute('ROLLBACK')
                raise RunConflict('Inputs or configuration changed for this run')
            changed = db.execute(
                "UPDATE harness_runs SET status='retry_ready',updated=? WHERE id=? AND status IN ('running','failed')",
                (time.time(), run_id),
            ).rowcount
            if not changed:
                db.execute('ROLLBACK')
                raise RunConflict('Run is not recoverable')
            self._event(db, run_id, 'retry_authorized')
            db.execute('COMMIT')

    def inspect(self, run_id):
        with self._db() as db:
            row = db.execute(
                'SELECT status,attempt,updated FROM harness_runs WHERE id=?', (run_id,)
            ).fetchone()
            events = [
                x[0]
                for x in db.execute('SELECT event FROM harness_events WHERE run_id=? ORDER BY seq', (run_id,))
            ]
        if row is None:
            raise KeyError('Unknown run')
        return {
            'run_id': run_id,
            'status': row[0],
            'attempt': row[1],
            'updated': row[2],
            'evaluation': {
                'events': len(events),
                'starts': events.count('started'),
                'completions': events.count('completed'),
                'failures': events.count('failed'),
                'retries_authorized': events.count('retry_authorized'),
                'scope': 'Operational only; no clinical quality assessment.',
            },
        }
