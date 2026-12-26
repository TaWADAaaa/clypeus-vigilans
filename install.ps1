$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    python -m venv (Join-Path $root '.venv')
    & $python -m pip install -r (Join-Path $root 'requirements.txt')
}

& (Join-Path $root 'build.ps1')
$exe = Join-Path $root 'dist\ClypeusVigilans.exe'
if (-not (Test-Path -LiteralPath $exe)) { throw 'The generated executable was not found.' }

$installDir = Join-Path $env:LOCALAPPDATA 'Clypeus Vigilans'
New-Item -ItemType Directory -Path $installDir -Force | Out-Null
$installedExe = Join-Path $installDir 'ClypeusVigilans.exe'

# Stop an existing copy so upgrades can replace the executable cleanly.
$running = Get-Process -Name 'ClypeusVigilans' -ErrorAction SilentlyContinue |
    Where-Object { $_.Path -eq $installedExe }
if ($running) {
    $running | Stop-Process -Force
    Start-Sleep -Milliseconds 500
}
Copy-Item -LiteralPath $exe -Destination $installedExe -Force

$desktop = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktop 'Clypeus Vigilans.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $installedExe
$shortcut.WorkingDirectory = $installDir
$shortcut.IconLocation = "$installedExe,0"
$shortcut.Description = 'Open Clypeus Vigilans'
$shortcut.Save()

$action = New-ScheduledTaskAction -Execute $installedExe -Argument '--no-browser'
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName 'Clypeus Vigilans' -Action $action -Trigger $trigger -Principal $principal -Force | Out-Null

Start-Process -FilePath $installedExe -ArgumentList '--no-browser' -WindowStyle Hidden
Write-Output "Installed at $installedExe"
Write-Output "Desktop shortcut created at $shortcutPath"
Write-Output 'Per-user automatic startup registered.'
