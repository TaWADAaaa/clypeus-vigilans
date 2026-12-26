# Clypeus Vigilans

Clypeus Vigilans is a lightweight local security sensor for Windows and Linux.
The dashboard prioritizes the current status, an on-demand scan, the process
monitor and the local activity log.

## Run from source

Python 3.10 or newer is required. The source dashboard uses only the standard
library. `psutil` is optional and provides richer process data.

```powershell
cd clypeus-vigilans
python run.py
```

Open `http://127.0.0.1:8765`. Add `--no-browser` to keep the dashboard closed.
On Windows, `Start-ClypeusVigilans.cmd` uses the local virtual environment.

## Build and install on Windows

Run PowerShell from this directory.

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\install.ps1
```

The installer creates `dist\ClypeusVigilans.exe`, copies it to
`%LOCALAPPDATA%\Clypeus Vigilans`, creates a desktop shortcut and registers a
per-user `Clypeus Vigilans` scheduled task at logon. The sensor stays on the
loopback address and the dashboard opens at `http://127.0.0.1:8765`.

Use `uninstall.ps1` to remove the executable, shortcut and scheduled task. The
user state directory is preserved so the activity log and quarantine are not
silently lost.

## Implemented features

- On-demand scanning with explainable local heuristics, file-size limits and
  optional ClamAV integration when `clamscan` is already installed.
- External process and resource monitoring through `psutil`, with a bounded
  Windows `tasklist` fallback.
- Parent-child process relationships, connection sampling when the OS provider
  allows it, and a local activity log retained for four days.
- Reversible quarantine, explicit restore/delete actions and a local domain
  allowlist.
- Timed protection pauses, configurable mini-scans and a background-widget
  preference.
- A branded white, red, orange and yellow dashboard with keyboard focus,
  responsive layout and reduced-motion support.

## Security boundaries

This is an experimental local security tool. It does not install kernel drivers,
inject into applications, execute discovered files or disable Windows Defender.
The server binds to `127.0.0.1`. Findings are never deleted automatically.
Heuristic results can contain false positives and do not replace an updated
signature engine or a certified endpoint product.

The resident component is deliberately small. ClamAV is invoked on demand
because a resident daemon does not fit the 670 MB and one-core target. State is
stored in `.clypeus-vigilans` under the user profile. Logs contain metadata and
are pruned after four days.

## Project files

- `run.py` starts the local dashboard.
- `sentinel/` contains the scanner, monitor, storage and quarantine services.
- `index.html`, `styles.css` and `app.js` contain the dashboard UI.
- `build.ps1`, `install.ps1` and `uninstall.ps1` manage the Windows build.
- `DESIGN.md` records the visual direction and interface states.
- `RESEARCH.md` records the open-source references and integration decisions.
