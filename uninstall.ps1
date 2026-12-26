$ErrorActionPreference = 'Stop'
Unregister-ScheduledTask -TaskName 'Clypeus Vigilans' -Confirm:$false -ErrorAction SilentlyContinue
$installDir = Join-Path $env:LOCALAPPDATA 'Clypeus Vigilans'
$desktopLink = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Clypeus Vigilans.lnk'
if (Test-Path -LiteralPath $desktopLink) { Remove-Item -LiteralPath $desktopLink -Force }
if (Test-Path -LiteralPath $installDir) { Remove-Item -LiteralPath $installDir -Recurse -Force }
Write-Output 'Clypeus Vigilans was uninstalled. User state in .clypeus-vigilans was preserved.'
