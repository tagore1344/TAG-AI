@echo off
setlocal
title TAG AI Launcher

REM Always launch from the repository folder, regardless of shortcut location.
cd /d "%~dp0"

REM Local Ollama installation and model directory on this computer.
set "OLLAMA_MODELS=D:\AI\Models\Ollama"
set "OLLAMA_EXE=D:\AI\Ollama\Application\ollama.exe"
set "OLLAMA_API=http://localhost:11434/api/tags"
set "PYTHON_EXE=%~dp0.venv\Scripts\python.exe"
set "TAG_AI_ENTRY=%~dp0run_tag_ai.py"

echo.
echo ==========================================
echo              TAG AI STARTUP
echo ==========================================
echo.

if not exist "%PYTHON_EXE%" (
    echo [ERROR] TAG-AI virtual environment was not found:
    echo         %PYTHON_EXE%
    echo Run the project setup and install its requirements first.
    pause
    exit /b 1
)

if not exist "%TAG_AI_ENTRY%" (
    echo [ERROR] run_tag_ai.py was not found in:
    echo         %~dp0
    pause
    exit /b 1
)

if not exist "%OLLAMA_EXE%" (
    echo [ERROR] Ollama executable was not found:
    echo         %OLLAMA_EXE%
    echo Check the Ollama installation path in Start_TAG_AI.bat.
    pause
    exit /b 1
)

echo [1/2] Checking local Ollama service...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "$ErrorActionPreference='Stop'; $uri='%OLLAMA_API%'; try { Invoke-RestMethod -Uri $uri -TimeoutSec 2 | Out-Null; Write-Host '[OLLAMA] Already running.' } catch { Write-Host '[OLLAMA] Starting local service...'; $env:OLLAMA_MODELS='%OLLAMA_MODELS%'; Start-Process -FilePath '%OLLAMA_EXE%' -ArgumentList 'serve' -WindowStyle Hidden; $ready=$false; for ($i=0; $i -lt 30; $i++) { Start-Sleep -Seconds 1; try { Invoke-RestMethod -Uri $uri -TimeoutSec 2 | Out-Null; $ready=$true; break } catch {} }; if (-not $ready) { Write-Host '[ERROR] Ollama did not become ready within 30 seconds.'; exit 1 }; Write-Host '[OLLAMA] Ready.' }"
if errorlevel 1 (
    echo.
    echo [ERROR] Ollama could not be started. See the message above.
    pause
    exit /b 1
)

echo.
echo [2/2] Starting TAG AI...
echo.
"%PYTHON_EXE%" "%TAG_AI_ENTRY%"
set "TAG_AI_EXIT=%ERRORLEVEL%"

echo.
echo TAG AI has stopped with exit code %TAG_AI_EXIT%.
pause
exit /b %TAG_AI_EXIT%
