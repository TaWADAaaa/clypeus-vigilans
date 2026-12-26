from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import time
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable

from .storage import log_event, set_last_scan

MAX_FILES_DEFAULT = 10_000
SUSPICIOUS_NAMES = re.compile(r"(invoice|payment|document|update|crack|keygen|payload|urgent)", re.I)
DOUBLE_EXTENSION = re.compile(r"\.(pdf|docx?|xlsx?|jpg|png|txt)\.(exe|scr|js|vbs|cmd|bat|ps1)$", re.I)
SCRIPT_MARKERS = (b"powershell -enc", b"invoke-expression", b"wscript.shell", b"certutil -decode", b"curl http", b"wget http")


@dataclass
class Finding:
    path: str
    verdict: str
    score: int
    reasons: list[str]
    sha256: str | None = None
    engine: str = "clypeus-heuristic"


def iter_files(root: Path, max_files: int = MAX_FILES_DEFAULT) -> Iterable[Path]:
    if root.is_file():
        yield root
        return
    count = 0
    try:
        for path in root.rglob("*"):
            if count >= max_files:
                break
            if path.is_file() and not path.is_symlink() and not ({".git", "__pycache__", ".clypeus-vigilans"} & set(path.parts)):
                count += 1
                yield path
    except (OSError, PermissionError):
        return


def _safe_read_sample(path: Path, limit: int) -> bytes:
    try:
        with path.open("rb") as stream:
            return stream.read(limit)
    except (OSError, PermissionError):
        return b""


def inspect_file(path: Path, max_file_mb: int = 32) -> Finding | None:
    try:
        size = path.stat().st_size
    except (OSError, PermissionError):
        return None
    if size > max_file_mb * 1024 * 1024:
        return None
    reasons: list[str] = []
    score = 0
    name = path.name
    if DOUBLE_EXTENSION.search(name):
        score += 65
        reasons.append("suspicious double executable extension")
    if path.suffix.lower() in {".exe", ".dll", ".scr", ".msi", ".ps1", ".vbs", ".js", ".bat", ".cmd", ".sh"}:
        score += 8
        reasons.append("executable or script type")
    if SUSPICIOUS_NAMES.search(name) and path.suffix.lower() in {".exe", ".scr", ".js", ".vbs", ".ps1", ".bat", ".cmd"}:
        score += 25
        reasons.append("common lure filename")
    script_suffixes = {".ps1", ".vbs", ".js", ".bat", ".cmd", ".sh"}
    sample = _safe_read_sample(path, 128 * 1024).lower() if path.suffix.lower() in script_suffixes else b""
    marker_hits = [marker.decode("ascii", "ignore") for marker in SCRIPT_MARKERS if marker in sample]
    if marker_hits:
        score += min(40, 12 * len(marker_hits))
        reasons.append("download or execution pattern in content")
    sha256 = None
    if score >= 50 or path.suffix.lower() in {".exe", ".dll", ".scr", ".msi"}:
        try:
            digest = hashlib.sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                    digest.update(chunk)
            sha256 = digest.hexdigest()
        except (OSError, PermissionError):
            pass
    verdict = "high" if score >= 70 else "medium" if score >= 35 else "clean"
    return Finding(str(path), verdict, score, reasons, sha256)


def find_clamscan() -> str | None:
    return shutil.which("clamscan")


def scan_with_clamav(path: Path, timeout: int = 90) -> list[Finding]:
    executable = find_clamscan()
    if not executable:
        return []
    try:
        arguments = [executable, "--infected", "--no-summary"]
        if path.is_dir():
            arguments.append("--recursive")
        arguments.append(str(path))
        completed = subprocess.run(arguments, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired):
        return []
    findings: list[Finding] = []
    for line in completed.stdout.splitlines():
        if " FOUND" in line:
            item = line.split(":", 1)[0]
            findings.append(Finding(item, "high", 100, ["ClamAV detection"], engine="clamav"))
    return findings


def scan(path_text: str, max_file_mb: int = 32, use_clamav: bool = True) -> dict:
    started = time.time()
    path = Path(path_text).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(path)
    findings: list[Finding] = []
    files = 0
    for file_path in iter_files(path):
        files += 1
        item = inspect_file(file_path, max_file_mb)
        if item and item.verdict != "clean":
            findings.append(item)
    clamav_findings = scan_with_clamav(path) if use_clamav else []
    by_path = {item.path: item for item in findings}
    for item in clamav_findings:
        by_path[item.path] = item
    findings = list(by_path.values())
    summary = {"path": str(path), "files": files, "findings": len(findings), "high": sum(item.verdict == "high" for item in findings), "medium": sum(item.verdict == "medium" for item in findings), "duration_ms": round((time.time() - started) * 1000), "engine": "Clypeus heuristics" + (" + ClamAV" if find_clamscan() and use_clamav else ""), "items": [asdict(item) for item in findings[:200]], "ts": time.time()}
    set_last_scan(summary)
    log_event("scan", f"Scan complete: {path}", **{k: summary[k] for k in ("files", "findings", "high", "medium", "duration_ms")})
    return summary
