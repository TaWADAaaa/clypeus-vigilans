from __future__ import annotations

import json
import mimetypes
import os
import sys
import threading
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .config import load_state, save_state
from .monitor import ProcessMonitor
from .quarantine import delete_permanently, list_items, move_to_quarantine, restore
from .scanner import find_clamscan, scan
from .storage import clear_events, log_event, prune_events, read_events

def _web_dir() -> Path:
    """Resolve static files both from source and a PyInstaller bundle."""
    configured = os.environ.get("CLYPEUS_VIGILANS_WEB_DIR", os.environ.get("SENTINEL_SHIELD_WEB_DIR"))
    if configured:
        return Path(configured)
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    bundled = bundle_root / "web"
    if bundled.is_dir():
        return bundled
    return Path(__file__).resolve().parent.parent


WEB_DIR = _web_dir()


class SentinelRuntime:
    def __init__(self) -> None:
        self.monitor = ProcessMonitor(); self.monitor.start()
        self.last_prune = 0.0; self.started_at = time.time()
        self._scheduler_stop = threading.Event()
        self._scheduler = threading.Thread(target=self._mini_scan_loop, name="clypeus-mini-scans", daemon=True)
        self._scheduler.start()

    def _mini_scan_loop(self) -> None:
        # The default list is empty, so no background scan starts until the
        # user explicitly adds paths in settings.
        while not self._scheduler_stop.wait(60):
            state = load_state()
            protection = state.get("protection", {})
            paths = state.get("scan_paths", [])
            if not protection.get("mini_scans", True) or not paths:
                continue
            interval = max(15, int(state.get("scan_interval_minutes", 60)))
            last = float(state.get("last_mini_scan", 0) or 0)
            if time.time() - last < interval * 60:
                continue
            state["last_mini_scan"] = time.time(); save_state(state)
            for target in paths[:3]:
                try:
                    scan(target, int(state.get("max_file_mb", 32)), use_clamav=False)
                except (OSError, ValueError):
                    log_event("mini_scan_error", f"Could not scan {target}")

    def maybe_prune(self) -> None:
        if time.time() - self.last_prune > 3600:
            prune_events(); self.last_prune = time.time()

    def status(self) -> dict:
        self.maybe_prune(); state = load_state()
        state["paused_until"] = {k: v for k, v in state.get("paused_until", {}).items() if float(v) > time.time()}
        save_state(state)
        return {"version": "0.1.0", "uptime_s": round(time.time() - self.started_at), "protection": state.get("protection", {}), "paused_until": state.get("paused_until", {}), "allowed_domains": state.get("allowed_domains", []), "scan_paths": state.get("scan_paths", []), "scan_interval_minutes": state.get("scan_interval_minutes", 60), "last_scan": state.get("last_scan"), "monitor": self.monitor.snapshot(), "resources": self.monitor.resource_usage(), "engines": {"clypeus": True, "clamav": bool(find_clamscan())}, "budget": {"ram_mb": 670, "agent_budget_mb": 100, "mode": "low-frequency sampling"}}


class Handler(BaseHTTPRequestHandler):
    runtime: SentinelRuntime

    def log_message(self, format: str, *args) -> None:
        return

    def _send(self, payload, status=HTTPStatus.OK) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(body))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(body)

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length > 1_000_000: raise ValueError("payload too large")
        return json.loads((self.rfile.read(length) if length else b"{}").decode("utf-8"))

    def do_GET(self) -> None:
        path = urlparse(self.path).path
        if path == "/api/status": return self._send(self.runtime.status())
        if path == "/api/activity": return self._send({"items": read_events(120)})
        if path == "/api/quarantine": return self._send({"items": list_items()})
        if path == "/api/monitor": return self._send(self.runtime.monitor.snapshot())
        return self._serve_static(path)

    def _serve_static(self, path: str) -> None:
        relative = "index.html" if path in {"", "/"} else path.lstrip("/")
        candidate = (WEB_DIR / relative).resolve()
        if WEB_DIR not in candidate.parents and candidate != WEB_DIR: return self._send({"error": "invalid route"}, HTTPStatus.BAD_REQUEST)
        if not candidate.is_file(): return self._send({"error": "not found"}, HTTPStatus.NOT_FOUND)
        body = candidate.read_bytes(); self.send_response(HTTPStatus.OK); self.send_header("Content-Type", mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        try:
            data = self._read_json()
            if path == "/api/scan":
                target = str(data.get("path", "")).strip()
                if not target: return self._send({"error": "provide a path"}, HTTPStatus.BAD_REQUEST)
                state = load_state(); return self._send(scan(target, int(state.get("max_file_mb", 32)), bool(data.get("clamav", True))))
            if path == "/api/activity/clear":
                clear_events(); return self._send({"ok": True})
            if path == "/api/settings":
                state = load_state()
                if data.get("allowed_domains") is not None: state["allowed_domains"] = [str(x).strip().lower() for x in data["allowed_domains"] if str(x).strip()][:200]
                if "scan_paths" in data: state["scan_paths"] = [str(x).strip() for x in data["scan_paths"] if str(x).strip()][:20]
                if "scan_interval_minutes" in data: state["scan_interval_minutes"] = max(15, min(1440, int(data["scan_interval_minutes"])))
                if "last_scan" in data: state["last_scan"] = data["last_scan"]
                if "protection" in data: state["protection"].update({key: bool(value) for key, value in data["protection"].items() if key in state["protection"]})
                save_state(state); log_event("settings", "Settings updated"); return self._send(self.runtime.status())
            if path == "/api/protection/pause":
                feature = str(data.get("feature", "real_time")); minutes = max(1, min(24 * 60, int(data.get("minutes", 15))))
                state = load_state(); state["paused_until"][feature] = time.time() + minutes * 60; save_state(state); log_event("protection_pause", f"Protection paused: {feature}", minutes=minutes); return self._send(self.runtime.status())
            if path == "/api/protection/resume":
                feature = str(data.get("feature", "real_time")); state = load_state(); state["paused_until"].pop(feature, None); save_state(state); log_event("protection_resume", f"Protection resumed: {feature}"); return self._send(self.runtime.status())
            if path == "/api/quarantine": return self._send(move_to_quarantine(str(data.get("path", "")), str(data.get("reason", "manual review"))), HTTPStatus.CREATED)
            if path.startswith("/api/quarantine/"):
                item_id = path.rsplit("/", 1)[-1]
                if str(data.get("action", "restore")) == "delete": delete_permanently(item_id); return self._send({"ok": True})
                return self._send(restore(item_id))
            return self._send({"error": "route not found"}, HTTPStatus.NOT_FOUND)
        except FileNotFoundError as exc:
            return self._send({"error": f"not found: {exc}"}, HTTPStatus.NOT_FOUND)
        except (ValueError, KeyError, FileExistsError, OSError) as exc:
            return self._send({"error": str(exc)}, HTTPStatus.BAD_REQUEST)


class SentinelServer(ThreadingHTTPServer):
    def __init__(self, server_address):
        self.runtime = SentinelRuntime(); handler = type("SentinelHandler", (Handler,), {"runtime": self.runtime}); super().__init__(server_address, handler)

    def server_close(self) -> None:
        self.runtime._scheduler_stop.set()
        self.runtime.monitor.stop(); super().server_close()
