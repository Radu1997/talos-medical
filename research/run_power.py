"""Temporary Windows idle-sleep inhibition for a foreground batch process."""
from contextlib import contextmanager
import ctypes
import sys
import warnings

ES_CONTINUOUS = 0x80000000
ES_SYSTEM_REQUIRED = 0x00000001


@contextmanager
def keep_system_awake():
    # Thread-scoped: released on normal exit, interruption, or process termination.
    # Does not require the display to stay on or alter the power plan.
    if sys.platform != 'win32':
        yield
        return
    set_state = ctypes.windll.kernel32.SetThreadExecutionState
    set_state.argtypes = [ctypes.c_uint]
    set_state.restype = ctypes.c_uint
    previous = set_state(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)
    if not previous:
        warnings.warn('Could not inhibit automatic idle sleep; keep this computer awake during generation.', RuntimeWarning)
    try:
        yield
    finally:
        if previous:
            set_state(previous)
