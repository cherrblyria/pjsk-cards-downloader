"""Shared console output helper."""

import threading

_print_lock = threading.Lock()


def log(message):
    """Print a line atomically, even when called from worker threads."""
    with _print_lock:
        print(message, flush=True)
