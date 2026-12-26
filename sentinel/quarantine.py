from __future__ import annotations

import json
import shutil
import time
import uuid
from pathlib import Path
from typing import Any

from .config import QUARANTINE_DIR, ensure_dirs
from .storage import log_event

INDEX = QUARANTINE_DIR / "index.json"


def _read() -> list[dict[str, Any]]:
    ensure_dirs()
    try:
        return json.loads(INDEX.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []


def _write(items: list[dict[str, Any]]) -> None:
    ensure_dirs()
    INDEX.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")


def list_items() -> list[dict[str, Any]]:
    return [item for item in _read() if Path(item["stored_path"]).exists()]


def move_to_quarantine(path_text: str, reason: str = "manual review") -> dict[str, Any]:
    source = Path(path_text).expanduser().resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    ensure_dirs()
    item_id = uuid.uuid4().hex[:12]
    stored = QUARANTINE_DIR / f"{item_id}.item"
    shutil.move(str(source), stored)
    item = {"id": item_id, "original_path": str(source), "stored_path": str(stored), "reason": reason, "ts": time.time()}
    items = _read(); items.append(item); _write(items)
    log_event("quarantine", f"Item moved to quarantine: {source}", item_id=item_id)
    return item


def restore(item_id: str) -> dict[str, Any]:
    items = _read()
    for item in items:
        if item["id"] != item_id:
            continue
        stored, destination = Path(item["stored_path"]), Path(item["original_path"])
        if not stored.exists():
            raise FileNotFoundError(stored)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists():
            raise FileExistsError(destination)
        shutil.move(str(stored), destination); items.remove(item); _write(items)
        log_event("quarantine_restore", f"Item restored: {destination}", item_id=item_id)
        return item
    raise KeyError(item_id)


def delete_permanently(item_id: str) -> None:
    items = _read()
    for item in items:
        if item["id"] == item_id:
            Path(item["stored_path"]).unlink(missing_ok=True); items.remove(item); _write(items)
            log_event("quarantine_delete", "Item deleted from quarantine", item_id=item_id)
            return
    raise KeyError(item_id)
