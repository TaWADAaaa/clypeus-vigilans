from __future__ import annotations

import json
import time
from typing import Any

from .config import EVENTS_FILE, ensure_dirs, load_state, save_state

RETENTION_SECONDS = 4 * 24 * 60 * 60


def log_event(kind: str, message: str, **data: Any) -> None:
    ensure_dirs()
    record = {"ts": time.time(), "kind": kind, "message": message, **data}
    with EVENTS_FILE.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def read_events(limit: int = 80) -> list[dict[str, Any]]:
    if not EVENTS_FILE.exists():
        return []
    records: list[dict[str, Any]] = []
    try:
        for line in EVENTS_FILE.read_text(encoding="utf-8").splitlines()[-limit:]:
            try:
                records.append(json.loads(line))
            except ValueError:
                continue
    except OSError:
        return []
    return list(reversed(records))


def prune_events(now: float | None = None) -> int:
    if not EVENTS_FILE.exists():
        return 0
    cutoff = (now or time.time()) - RETENTION_SECONDS
    kept: list[str] = []
    removed = 0
    for line in EVENTS_FILE.read_text(encoding="utf-8").splitlines():
        try:
            item = json.loads(line)
            if float(item.get("ts", 0)) >= cutoff:
                kept.append(line)
            else:
                removed += 1
        except (ValueError, TypeError):
            removed += 1
    EVENTS_FILE.write_text("\n".join(kept) + ("\n" if kept else ""), encoding="utf-8")
    return removed


def clear_events() -> None:
    ensure_dirs()
    EVENTS_FILE.write_text("", encoding="utf-8")


def set_last_scan(summary: dict[str, Any]) -> None:
    state = load_state()
    state["last_scan"] = summary
    save_state(state)
