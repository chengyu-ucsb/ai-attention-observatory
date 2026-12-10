"""Bounded retention for verbose discovery run receipts."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

MAX_RUN_HISTORY_ENTRIES = 52
MAX_RUN_HISTORY_BYTES = 64 * 1024 * 1024

def _encoded(history):
    return json.dumps(history, indent=2) + "\n"

def _encoded_size(history):
    return len(_encoded(history).encode("utf-8"))

def compact_run_history(prior, *, max_entries=MAX_RUN_HISTORY_ENTRIES,
                        max_bytes=MAX_RUN_HISTORY_BYTES):
    """Keep the newest complete receipts within count and byte budgets."""
    if not isinstance(prior, list):
        raise TypeError("Run history must be a list")
    if max_entries < 1 or max_bytes < 1:
        raise ValueError("Run history bounds must be positive")
    history = [item for item in prior if isinstance(item, dict)][-max_entries:]
    while len(history) > 1 and _encoded_size(history) > max_bytes:
        history.pop(0)
    if _encoded_size(history) > max_bytes:
        raise ValueError("A single run receipt exceeds the bounded history budget")
    return history

def bounded_run_history(prior, run, *, max_entries=MAX_RUN_HISTORY_ENTRIES,
                        max_bytes=MAX_RUN_HISTORY_BYTES):
    """Replace the current date, then apply the shared retention budget."""
    if not isinstance(prior, list) or not isinstance(run, dict):
        raise TypeError("Run history must be a list and the new receipt must be an object")
    date = run.get("date")
    history = [item for item in prior
               if isinstance(item, dict) and item.get("date") != date]
    history.append(run)
    return compact_run_history(history, max_entries=max_entries, max_bytes=max_bytes)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    history = json.loads(args.path.read_text())
    compacted = compact_run_history(history)
    if compacted != history:
        args.path.write_text(_encoded(compacted))

if __name__ == "__main__":
    main()
