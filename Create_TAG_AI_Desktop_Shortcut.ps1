<#
Creates or refreshes the TAG AI Desktop shortcut.
Run after pulling the repository:
powershell -NoProfile -ExecutionPolicy Bypass -File .\Create_TAG_AI_Desktop_Shortcut.ps1
#>

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$launcher = Join-Path $repoRoot "Start_TAG_AI.ps1"

if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
    throw "TAG AI PowerShell launcher not found: $launcher"
}

$desktop = [Environment]::GetFolderPath("Desktop")
if ([string]::IsNullOrWhiteSpace($desktop)) {
    throw "Windows Desktop folder could not be located."
}

$shortcutPath = Join-Path $desktop "TAG AI.lnk"
$powershellExe = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"

$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $powershellExe
$shortcut.Arguments = '-NoLogo -NoProfile -ExecutionPolicy Bypass -File "' + $launcher + '"'
$shortcut.WorkingDirectory = $repoRoot
$shortcut.Description = "Launch TAG AI desktop assistant"
$shortcut.WindowStyle = 1
$shortcut.Save()

Write-Host ""
Write-Host "TAG AI desktop shortcut created or updated:" -ForegroundColor Green
Write-Host $shortcutPath
Write-Host ""
Write-Host "Double-click 'TAG AI' on your Desktop to launch the assistant."
