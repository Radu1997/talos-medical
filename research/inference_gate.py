"""Cross-process GPU request slots, without serializing public-data retrieval."""

from contextlib import contextmanager
import os, time
from pathlib import Path


@contextmanager
def acquire_slot(directory, slots=4):
    if not directory:
        yield
        return
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    if slots < 1:
        raise ValueError('slots must be positive')
    handle = None
    while handle is None:
        for index in range(slots):
            f = (root / f'slot-{index}.lock').open('a+b')
            try:
                if os.name == 'nt':
                    import msvcrt

                    f.seek(0)
                    msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                else:
                    import fcntl

                    fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                handle = f
                break
            except (BlockingIOError, OSError):
                f.close()
        if handle is None:
            time.sleep(0.2)
    try:
        yield
    finally:
        if os.name == 'nt':
            import msvcrt

            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()
