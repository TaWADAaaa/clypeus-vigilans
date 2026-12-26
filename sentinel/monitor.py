from __future__ import annotations

import os
import platform
import csv
import io
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any


class ProcessMonitor:
    """Low-frequency process relationship monitor. psutil is optional."""

    def __init__(self, interval: int = 15) -> None:
        self.interval = max(5, interval)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._processes: list[dict[str, Any]] = []
        self._relationships: list[dict[str, Any]] = []
        self._connections: list[dict[str, Any]] = []
        self._samples: deque[dict[str, Any]] = deque(maxlen=120)
        try:
            import psutil  # type: ignore
            self.psutil = psutil
        except ImportError:
            self.psutil = None

    @property
    def available(self) -> bool:
        return self.psutil is not None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="clypeus-monitor", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1)

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(self.interval)

    def sample(self) -> None:
        if not self.available:
            self._sample_fallback()
            return
        psutil = self.psutil
        processes: list[dict[str, Any]] = []
        relationships: list[dict[str, Any]] = []
        connections: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "ppid", "name", "exe", "username", "cpu_percent", "memory_info"]):
            try:
                info = proc.info
                memory = info.get("memory_info")
                processes.append({"pid": info.get("pid"), "ppid": info.get("ppid"), "name": info.get("name") or "?", "exe": info.get("exe") or "", "user": info.get("username") or "", "cpu": round(float(info.get("cpu_percent") or 0), 1), "memory_mb": round((memory.rss if memory else 0) / 1024 / 1024, 1)})
                if info.get("ppid"):
                    relationships.append({"parent": info["ppid"], "child": info["pid"], "name": info.get("name") or "?"})
                if len(processes) >= 120:
                    break
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        try:
            for conn in psutil.net_connections(kind="inet")[:80]:
                if conn.raddr:
                    connections.append({"pid": conn.pid, "status": conn.status, "local": f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "", "remote": f"{conn.raddr.ip}:{conn.raddr.port}"})
        except (psutil.AccessDenied, OSError):
            pass
        with self._lock:
            names = {item["pid"]: item["name"] for item in processes}
            for edge in relationships:
                edge["parent_name"] = names.get(edge["parent"], f"PID {edge['parent']}")
                edge["child_name"] = names.get(edge["child"], edge.get("name", f"PID {edge['child']}"))
            self._processes = processes
            self._relationships = relationships
            self._connections = connections
            self._samples.append({"ts": time.time(), "processes": len(processes), "connections": len(connections)})

    def _sample_fallback(self) -> None:
        """Use a bounded OS command when psutil is not installed.

        This keeps the dashboard informative without adding a dependency or
        requiring administrator rights. Network details remain unavailable in
        this fallback mode.
        """
        processes: list[dict[str, Any]] = []
        if platform.system() == "Windows":
            try:
                completed = subprocess.run(["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=4, check=False)
                for row in csv.reader(io.StringIO(completed.stdout)):
                    if len(row) < 5:
                        continue
                    memory_text = row[4].replace(".", "").replace(",", "").replace(" K", "")
                    try:
                        memory_mb = round(int(memory_text) / 1024, 1)
                    except ValueError:
                        memory_mb = 0.0
                    processes.append({"pid": row[1], "ppid": None, "name": row[0], "exe": "", "user": "", "cpu": None, "memory_mb": memory_mb})
                    if len(processes) >= 80:
                        break
            except (OSError, subprocess.TimeoutExpired):
                pass
        else:
            proc_dir = "/proc"
            try:
                for entry in os.listdir(proc_dir):
                    if not entry.isdigit():
                        continue
                    status = Path(proc_dir, entry, "status")
                    name, memory_mb = entry, 0.0
                    for line in status.read_text(errors="ignore").splitlines():
                        if line.startswith("Name:"):
                            name = line.split("\t", 1)[-1]
                        elif line.startswith("VmRSS:"):
                            memory_mb = round(int(line.split()[1]) / 1024, 1)
                    processes.append({"pid": int(entry), "ppid": None, "name": name, "exe": "", "user": "", "cpu": None, "memory_mb": memory_mb})
                    if len(processes) >= 80:
                        break
            except OSError:
                pass
        with self._lock:
            self._processes = processes
            self._relationships = []
            self._connections = []
            self._samples.append({"ts": time.time(), "processes": len(processes), "connections": 0})

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            processes = sorted(self._processes, key=lambda p: (p["memory_mb"], p["cpu"]), reverse=True)[:40]
            return {"available": bool(processes) or self.available, "provider": "psutil" if self.available else "tasklist/procfs", "platform": platform.system(), "processes": processes, "relationships": self._relationships[-80:], "connections": self._connections[-80:], "samples": list(self._samples)}

    def resource_usage(self) -> dict[str, Any]:
        if not self.available:
            if platform.system() == "Windows":
                try:
                    completed = subprocess.run(["tasklist", "/FI", f"PID eq {os.getpid()}", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=4, check=False)
                    rows = list(csv.reader(io.StringIO(completed.stdout)))
                    if rows and len(rows[0]) >= 5:
                        memory_text = rows[0][4].replace(".", "").replace(",", "").replace(" K", "")
                        return {"available": True, "cpu_percent": None, "memory_mb": round(int(memory_text) / 1024, 1)}
                except (OSError, ValueError, subprocess.TimeoutExpired):
                    pass
            return {"available": False, "cpu_percent": None, "memory_mb": None}
        try:
            return {"available": True, "cpu_percent": self.psutil.cpu_percent(interval=None), "memory_mb": round(self.psutil.Process(os.getpid()).memory_info().rss / 1024 / 1024, 1)}
        except (OSError, self.psutil.Error):
            return {"available": False, "cpu_percent": None, "memory_mb": None}
