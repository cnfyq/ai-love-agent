@echo off
chcp 65001 >nul
cd /d "%~dp0"

where uv >nul 2>nul
if errorlevel 1 (
  echo [ERROR] uv not found. Install it first:
  echo   powershell -c "irm https://astral.sh/uv/install.ps1 ^| iex"
  pause
  exit /b 1
)

echo [1/3] uv sync - syncing dependencies...
uv sync || goto :fail

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo [2/3] .env created. Please set DASHSCOPE_API_KEY, then run start.cmd again.
  notepad ".env"
  pause
  exit /b 1
)

echo [2/3] .env found.
echo [3/3] Starting server at http://localhost:8123 ...
uv run uvicorn app.main:app --host 0.0.0.0 --port 8123 --reload
exit /b 0

:fail
echo Dependency sync failed. Check your network and try again.
pause
exit /b 1
