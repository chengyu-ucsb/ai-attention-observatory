"""Bound the live scholarly cursor file without discarding old checkpoints.

GitHub rejects individual files larger than 100 MiB.  Discovery rows are kept
for resumability, so completed publication weeks are moved into one validated
archive file per week once they fall outside the live retention window.
Provider cooldowns and unresolved date retries remain in the live state.
"""
from __future__ import annotations

import argparse
import datetime as dt
import gzip
import json
import os
from pathlib import Path
import tempfile

from academic_state_schema import SCHEMA, strict_json_loads, validate_state


ARCHIVE_KIND = "academic_discovery_window_archive"
MAX_ARCHIVE_BYTES = 95 * 1024 * 1024


def _atomic_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, name = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def _week_start(day: dt.date) -> dt.date:
    return day - dt.timedelta(days=day.weekday())


def _validate_archive(value: dict, expected_week: str) -> None:
    if not isinstance(value, dict) or set(value) != {"schema_version", "kind", "week", "windows"}:
        raise ValueError("Invalid academic discovery archive")
    if value["schema_version"] != SCHEMA or value["kind"] != ARCHIVE_KIND or value["week"] != expected_week:
        raise ValueError("Invalid academic discovery archive")
    validate_state({"schema_version": SCHEMA, "providers": {}, "windows": value["windows"]})


def archive_inactive_windows(path: Path, archive_dir: Path, *, today: dt.date, keep_weeks: int = 2) -> dict:
    if keep_weeks < 1:
        raise ValueError("keep_weeks must be at least one")
    state = strict_json_loads(path.read_text())
    validate_state(state)
    cutoff = _week_start(today) - dt.timedelta(weeks=keep_weeks)
    groups: dict[str, dict] = {}
    retained = {}
    for window_id, window in state["windows"].items():
        end = dt.date.fromisoformat(window["window"]["to"])
        if end < cutoff:
            week = _week_start(end).isoformat()
            groups.setdefault(week, {})[window_id] = window
        else:
            retained[window_id] = window

    archived = 0
    for week, windows in sorted(groups.items()):
        target = archive_dir / f"{week}.json.gz"
        existing = {"schema_version": SCHEMA, "kind": ARCHIVE_KIND, "week": week, "windows": {}}
        if target.exists():
            existing = strict_json_loads(gzip.decompress(target.read_bytes()).decode())
            _validate_archive(existing, week)
        for window_id, window in windows.items():
            prior = existing["windows"].get(window_id)
            if prior is not None and prior != window:
                raise ValueError("Archived discovery window changed; explicit recovery review required")
            existing["windows"][window_id] = window
        _validate_archive(existing, week)
        payload = gzip.compress(json.dumps(existing, ensure_ascii=False, separators=(",", ":"),
                                           allow_nan=False).encode() + b"\n", compresslevel=9, mtime=0)
        if len(payload) > MAX_ARCHIVE_BYTES:
            raise ValueError("Academic discovery archive would exceed the safe GitHub file limit")
        _atomic_bytes(target, payload)
        archived += len(windows)

    if archived:
        state["windows"] = retained
        validate_state(state)
        _atomic_bytes(path, json.dumps(state, ensure_ascii=False, separators=(",", ":"),
                                      allow_nan=False).encode() + b"\n")
    return {"archived_windows": archived, "retained_windows": len(retained), "cutoff": cutoff.isoformat()}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", default="data/academic-discovery-state.json")
    parser.add_argument("--archive-dir", default="data/academic-discovery-archive")
    parser.add_argument("--keep-weeks", type=int, default=2)
    args = parser.parse_args()
    result = archive_inactive_windows(Path(args.state), Path(args.archive_dir),
                                      today=dt.datetime.now(dt.timezone.utc).date(), keep_weeks=args.keep_weeks)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
