<#
TAG AI Windows launcher.
- Starts the local Ollama server when it is not already available.
- Waits for the Ollama API with a bounded timeout.
- Starts TAG AI using the project's own Python virtual environment.
#>

$ErrorActionPreference = "Stop"

try {
$root = (Resolve-Path -LiteralPath $PSScriptRoot).Path
Set-Location -LiteralPath $root

$env:OLLAMA_MODELS = "D:\AI\Models\Ollama"
$ollamaExe = "D:\AI\Ollama\Application\ollama.exe"
$ollamaUri = "http://127.0.0.1:11434/api/tags"
$pythonExe = Join-Path $root ".venv\Scripts\python.exe"
$entryPoint = Join-Path $root "run_tag_ai.py"

Write-Host ""
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host "             TAG AI STARTUP"
Write-Host "==========================================" -ForegroundColor Cyan
Write-Host ""

if (-not (Test-Path -LiteralPath $pythonExe -PathType Leaf)) {
    throw "TAG-AI virtual environment not found: $pythonExe"
}
if (-not (Test-Path -LiteralPath $entryPoint -PathType Leaf)) {
    throw "TAG-AI entry point not found: $entryPoint"
}
if (-not (Test-Path -LiteralPath $ollamaExe -PathType Leaf)) {
    throw "Ollama executable not found: $ollamaExe"
}

function Test-OllamaApi {
    try {
        $null = Invoke-RestMethod -Uri $ollamaUri -Method Get -TimeoutSec 1
        return $true
    }
    catch {
        return $false
    }
}

Write-Host "[1/2] Checking Ollama..." -ForegroundColor Yellow
if (Test-OllamaApi) {
    Write-Host "[OLLAMA] Already running." -ForegroundColor Green
}
else {
    Write-Host "[OLLAMA] API is not responding. Starting Ollama..." -ForegroundColor Yellow
    try {
        Start-Process -FilePath $ollamaExe -ArgumentList @("serve") -WindowStyle Hidden
    }
    catch {
        throw "Could not start Ollama: $($_.Exception.Message)"
    }

    $ready = $false
    for ($attempt = 1; $attempt -le 30; $attempt++) {
        Start-Sleep -Seconds 1
        if (Test-OllamaApi) {
            $ready = $true
            break
        }
        Write-Progress -Activity "Starting Ollama" -Status "Waiting for local API ($attempt/30)" -PercentComplete (($attempt / 30) * 100)
    }
    Write-Progress -Activity "Starting Ollama" -Completed

    if (-not $ready) {
        throw "Ollama did not become ready within 30 seconds. Open Ollama once manually, then retry TAG AI."
    }
    Write-Host "[OLLAMA] Ready." -ForegroundColor Green
}

Write-Host ""
Write-Host "[2/2] Starting TAG AI..." -ForegroundColor Yellow
Write-Host ""

& $pythonExe $entryPoint
$exitCode = $LASTEXITCODE

if ($exitCode -ne 0) {
    Write-Host ""
    Write-Host "TAG AI exited with code $exitCode." -ForegroundColor Red
    Write-Host "Review the error output above." -ForegroundColor Yellow
    Read-Host "Press Enter to close this launcher"
}

exit $exitCode
}
catch {
    Write-Host ""
    Write-Host "[STARTUP ERROR] $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Check the paths and startup output above." -ForegroundColor Yellow
    Read-Host "Press Enter to close this launcher"
    exit 1
}
