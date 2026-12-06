"""Optional cross-process throttle for public source requests."""

import os, time
from pathlib import Path


def wait_turn(path, interval=0.5):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Binary file contains a lock byte plus an ASCII wall-clock timestamp.
    with path.open('a+b') as stream:
        if os.name == 'nt':
            import msvcrt

            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl

            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        try:
            stream.seek(1)
            raw = stream.read()
            try:
                last = float(raw.decode('ascii'))
            except (ValueError, UnicodeError):
                last = 0.0
            now = time.time()
            # Guard against corrupted or stale future timestamps.
            delay = max(0.0, min(interval, last + interval - now))
            time.sleep(delay)
            stream.seek(0)
            stream.truncate()
            stream.write(('0' + repr(time.time())).encode('ascii'))
            stream.flush()
        finally:
            if os.name == 'nt':
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
