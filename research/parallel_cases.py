"""Bounded case inference; ordered main-thread policy/checkpoint commits."""

from concurrent.futures import ThreadPoolExecutor


class CaseBatch:
    def __init__(self, workers=2):
        if not 1 <= workers <= 4:
            raise ValueError('Supported concurrency is between 1 and 4')
        self.workers = workers
        self.pool = ThreadPoolExecutor(max_workers=workers, thread_name_prefix='patient')
        self.pending = {}

    def obtain(self, index, rows, key, completed, factory):
        current = key(rows[index])
        if current not in self.pending:
            if self.pending:
                raise RuntimeError('Do not advance the policy snapshot with uncommitted cases')
            batch = [row for row in rows[index:] if key(row) not in completed][: self.workers]
            jobs = [(key(row), factory(row)) for row in batch]
            for identity, job in jobs:
                self.pending[identity] = self.pool.submit(job)
        future = self.pending[current]
        result = future.result()
        del self.pending[current]
        return result

    def close(self):
        self.pool.shutdown(wait=True, cancel_futures=True)
