"""Atomic JSON replacement with bounded retries for Windows reader locks."""

import json, os, tempfile, time
from pathlib import Path


def write_json(path, data, *, attempts=12, delay=0.05):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    fd, name = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        for attempt in range(attempts):
            try:
                os.replace(temporary, path)
                return
            except OSError as exc:
                retryable = isinstance(exc, PermissionError) or getattr(exc, 'winerror', None) in {5, 32, 33}
                if not retryable or attempt == attempts - 1:
                    raise
                time.sleep(min(delay * 2**attempt, 0.5))
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
