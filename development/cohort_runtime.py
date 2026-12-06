"""Bridge persisted subgoals to explicitly registered executors; no adapters."""
import json
import threading
from onkorag.development.cohort_executor import Executor


class CohortRuntime:
    def __init__(self, database, handlers, stop_event, operation_lock=None):
        self.executor = Executor(database, handlers, stop_event)
        self.operation_lock = operation_lock or threading.RLock()

    def sync(self):
        with self.executor.connect() as db:
            exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='cohort_subgoals'").fetchone()
            if not exists:
                return
            rows = db.execute('SELECT id,role,deps,objective,status FROM cohort_subgoals ORDER BY created,id').fetchall()
        self.executor.seed([{'id':k,'role':r,'depends_on':json.loads(d),'objective':o,'status':s}
                            for k,r,d,o,s in rows if r in {'variant_mapping','training_data','research'}])
        # Executor state becomes authoritative after initial seed; reconcile after
        # crashes between result commit and the display update as well.
        with self.executor.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for key, body in db.execute('SELECT id,task FROM execution_tasks').fetchall():
                db.execute('UPDATE cohort_subgoals SET status=? WHERE id=?', (json.loads(body)['status'],key))

    def reset_crashed_claims(self):
        """Clear running claims left by a crash/restart so select_next can proceed."""
        with self.executor.connect() as db:
            db.execute('BEGIN IMMEDIATE')
            for tid, task in db.execute("SELECT id, task FROM execution_tasks WHERE token IS NOT NULL").fetchall():
                body = json.loads(task)
                if body.get('status') == 'running':
                    body['status'] = 'queued'
                    body['attempts'] = 0
                    body['result'] = {}
                    db.execute("UPDATE execution_tasks SET task=?, token=NULL WHERE id=?", (json.dumps(body), tid))
                    db.execute("UPDATE cohort_subgoals SET status='queued' WHERE id=?", (tid,))

    def queue_reviewed(self, task_id):
        """Explicit supervisor transition only; never invoked by tick or Start."""
        with self.operation_lock:
            self.sync()
            with self.executor.connect() as db:
                db.execute('BEGIN IMMEDIATE')
                row = db.execute('SELECT task FROM execution_tasks WHERE id=?',(task_id,)).fetchone()
                if not row: raise ValueError('Unknown subgoal')
                task = json.loads(row[0])
                if task.get('status') != 'pending_supervisor': raise ValueError('Subgoal is not awaiting supervisor')
                task['status'] = 'queued'
                db.execute('UPDATE execution_tasks SET task=? WHERE id=?',(json.dumps(task),task_id))
                db.execute('UPDATE cohort_subgoals SET status=? WHERE id=?',('queued',task_id))

    def snapshot(self):
        state = self.executor.snapshot()
        state['unimplemented_handlers'] = [t['id'] for t in state['tasks']
                                          if not callable(self.executor.handlers.get(t['id'])) and t.get('status') != 'completed']
        return state

    def tick(self, code_work_pending=False):
        with self.operation_lock:
            if code_work_pending:
                return {'status':'waiting_for_code_work'}
            if self.executor.stop_event.is_set():
                return {'status':'stopped'}
            self.sync()
            result = self.executor.run_once()
            self.sync()
            return {**result, 'execution':self.snapshot()}
