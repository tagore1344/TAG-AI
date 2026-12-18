<#
Creates a Windows Desktop shortcut for TAG AI.
Run once after pulling the repository:
powershell -NoProfile -ExecutionPolicy Bypass -File .\Create_TAG_AI_Desktop_Shortcut.ps1
#>

$ErrorActionPreference = "Stop"
$repoRoot = (Resolve-Path -LiteralPath $PSScriptRoot).Path
$launcher = Join-Path $repoRoot "Start_TAG_AI.bat"

if (-not (Test-Path -LiteralPath $launcher -PathType Leaf)) {
    throw "TAG AI launcher not found: $launcher"
}

$desktop = [Environment]::GetFolderPath("Desktop")
if ([string]::IsNullOrWhiteSpace($desktop)) {
    throw "Windows Desktop folder could not be located."
}

$shortcutPath = Join-Path $desktop "TAG AI.lnk"
$wsh = New-Object -ComObject WScript.Shell
$shortcut = $wsh.CreateShortcut($shortcutPath)
$shortcut.TargetPath = Join-Path $env:SystemRoot "System32\cmd.exe"
$shortcut.Arguments = '/k "' + $launcher + '"'
$shortcut.WorkingDirectory = $repoRoot
$shortcut.Description = "Launch TAG AI desktop assistant"
$shortcut.WindowStyle = 1
$shortcut.Save()

Write-Host ""
Write-Host "TAG AI desktop shortcut created successfully:" -ForegroundColor Green
Write-Host $shortcutPath
Write-Host ""
Write-Host "Double-click 'TAG AI' on your Desktop to start the assistant."
