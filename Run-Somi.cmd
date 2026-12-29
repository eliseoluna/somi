@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist .venv\Scripts\python.exe (
    echo Run setup.cmd first.
    pause
    exit /b 1
)
set HF_HUB_OFFLINE=1
.venv\Scripts\python.exe -m somi.launch %*
if errorlevel 1 (
    pause
    exit /b 1
)
