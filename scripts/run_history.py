"""Bounded retention for verbose discovery run receipts."""
from __future__ import annotations
import json

MAX_RUN_HISTORY_ENTRIES = 52
MAX_RUN_HISTORY_BYTES = 64 * 1024 * 1024

def _encoded_size(history):
    return len((json.dumps(history, indent=2) + "\n").encode("utf-8"))

def bounded_run_history(prior, run, *, max_entries=MAX_RUN_HISTORY_ENTRIES,
                        max_bytes=MAX_RUN_HISTORY_BYTES):
    """Keep newest complete receipts without approaching GitHub's 100 MiB limit."""
    if not isinstance(prior, list) or not isinstance(run, dict):
        raise TypeError("Run history must be a list and the new receipt must be an object")
    if max_entries < 1 or max_bytes < 1:
        raise ValueError("Run history bounds must be positive")
    date = run.get("date")
    history = [item for item in prior
               if isinstance(item, dict) and item.get("date") != date]
    history = history[-(max_entries - 1):] if max_entries > 1 else []
    history.append(run)
    while len(history) > 1 and _encoded_size(history) > max_bytes:
        history.pop(0)
    if _encoded_size(history) > max_bytes:
        raise ValueError("A single run receipt exceeds the bounded history budget")
    return history
