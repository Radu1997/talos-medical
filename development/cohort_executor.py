"""Durable single-worker execution bridge with explicitly injected handlers.

No default handlers, external clients or patient input adapters are provided.
A crashed running claim stays running until reviewed; it is never retried blindly.
"""
import json
import sqlite3
import uuid
from onkorag.integrations.cohort_scheduler import select_next, apply_result


class Executor:
    def __init__(self, database, handlers, stop_event, max_attempts=2):
        self.database = str(database)
        self.handlers = dict(handlers)
        self.stop_event = stop_event
        self.max_attempts = max_attempts
        select_next([], max_attempts)
        with self.connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS execution_tasks (id TEXT PRIMARY KEY, priority INTEGER, task TEXT, token TEXT)')

    def connect(self):
        return sqlite3.connect(self.database, timeout=60)

    def seed(self, tasks):
        select_next(tasks, self.max_attempts)
        with self.connect() as db:
            for priority, task in enumerate(tasks):
                db.execute('INSERT OR IGNORE INTO execution_tasks VALUES (?,?,?,NULL)',
                           (task['id'], priority, json.dumps(task, allow_nan=False)))

    def snapshot(self):
        with self.connect() as db:
            tasks = [json.loads(row[0]) for row in db.execute('SELECT task FROM execution_tasks ORDER BY priority,id')]
        missing = [t['id'] for t in tasks if t.get('status') in ('pending','queued','failed')
                   and not callable(self.handlers.get(t['id']))]
        dispatch = [{**t, 'status':'pending_supervisor'} if t['id'] in missing else t for t in tasks]
        return {'tasks': tasks, 'scheduling': select_next(dispatch, self.max_attempts),
                'missing_handlers': missing, 'stopped': self.stop_event.is_set()}

    def run_once(self):
        if self.stop_event.is_set():
            return {'status': 'stopped'}
        token = uuid.uuid4().hex
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            rows = [json.loads(row[0]) for row in db.execute('SELECT task FROM execution_tasks ORDER BY priority,id')]
            # An absent executor blocks that task without starving unrelated work.
            dispatch = [{**t, 'status': 'pending_supervisor'}
                        if t.get('status') in ('pending','queued','failed') and not callable(self.handlers.get(t['id']))
                        else t for t in rows]
            decision = select_next(dispatch, self.max_attempts)
            if self.stop_event.is_set():
                return {'status': 'stopped'}
            key = decision['selected']
            if key is None:
                return {'status': 'waiting', 'scheduling': decision,
                        'missing_handlers': [t['id'] for t in rows if t.get('status') in ('pending','queued','failed') and not callable(self.handlers.get(t['id']))]}
            task = next(t for t in rows if t['id'] == key)
            task = {**task, 'status': 'running', 'attempts': task.get('attempts', 0) + 1}
            db.execute('UPDATE execution_tasks SET task=?, token=? WHERE id=?',
                       (json.dumps(task, allow_nan=False), token, key))
        try:
            # Supply an isolated value; handler cannot mutate the persisted claim.
            result = self.handlers[key](json.loads(json.dumps(task)))
            finished = apply_result(task, result)
            encoded = json.dumps(finished, allow_nan=False)
        except Exception:
            finished = apply_result(task, {'task_id':key, 'status':'failed', 'reason':'handler_failed_or_invalid_result'})
            encoded = json.dumps(finished)
        with self.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            changed = db.execute('UPDATE execution_tasks SET task=?, token=NULL WHERE id=? AND token=?',
                                 (encoded, key, token)).rowcount
            if changed != 1:
                raise RuntimeError('Execution claim changed; result was not recorded')
        return {'status': finished['status'], 'task_id': key}
