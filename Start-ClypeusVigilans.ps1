$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw "The Python environment was not found. Run the project installer first."
}
Set-Location -LiteralPath $projectRoot
& $python (Join-Path $projectRoot 'run.py') @args
