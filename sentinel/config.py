from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

# Keep the legacy variable as a migration path while exposing the product name
# for new installs and scripts.
APP_DIR = Path(
    os.environ.get(
        "CLYPEUS_VIGILANS_HOME",
        os.environ.get("CLYPEUS_VIGILANS_LEGACY_HOME", os.environ.get("SENTINEL_SHIELD_HOME", Path.home() / ".clypeus-vigilans")),
    )
)
STATE_FILE = APP_DIR / "state.json"
EVENTS_FILE = APP_DIR / "events.jsonl"
QUARANTINE_DIR = APP_DIR / "quarantine"
DEFAULTS: dict[str, Any] = {
    "protection": {"real_time": True, "relationship_agent": True, "mini_scans": True, "web_guard": True, "background_widget": False},
    "paused_until": {}, "allowed_domains": ["localhost", "127.0.0.1"], "scan_paths": [],
    "scan_interval_minutes": 60, "max_file_mb": 32, "last_scan": None,
}


def ensure_dirs() -> None:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    QUARANTINE_DIR.mkdir(parents=True, exist_ok=True)


def merge_defaults(current: dict[str, Any]) -> dict[str, Any]:
    result = json.loads(json.dumps(DEFAULTS))
    for key, value in current.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key].update(value)
        else:
            result[key] = value
    return result


def load_state() -> dict[str, Any]:
    ensure_dirs()
    if not STATE_FILE.exists():
        state = json.loads(json.dumps(DEFAULTS))
        save_state(state)
        return state
    try:
        current = json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        current = {}
    return merge_defaults(current)


def save_state(state: dict[str, Any]) -> None:
    ensure_dirs()
    temporary = STATE_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(STATE_FILE)
