$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw 'The virtual environment was not found. Run Start-ClypeusVigilans.ps1 or create it with Python.'
}

& $python -m pip install --disable-pip-version-check pyinstaller pillow
if ($LASTEXITCODE -ne 0) { throw 'Build tools could not be installed.' }

$addData = @(
    "$(Join-Path $root 'index.html');web",
    "$(Join-Path $root 'styles.css');web",
    "$(Join-Path $root 'app.js');web",
    "$(Join-Path $root 'assets');web/assets"
)
$args = @(
    '-m', 'PyInstaller', '--noconfirm', '--clean', '--onefile', '--noconsole',
    '--name', 'ClypeusVigilans', '--icon', (Join-Path $root 'assets\clypeus-vigilans.ico'),
    '--hidden-import', 'psutil', '--paths', $root
)
foreach ($item in $addData) { $args += @('--add-data', $item) }
$args += (Join-Path $root 'run.py')
& $python @args
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller could not generate ClypeusVigilans.exe.' }
Write-Output (Join-Path $root 'dist\ClypeusVigilans.exe')
