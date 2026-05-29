@echo off
REM ----------------------------------------------------------
REM Voice Interview Coach - one-click dev launcher (Windows)
REM ----------------------------------------------------------
setlocal

cd /d "%~dp0backend"

if not exist .env (
  echo [setup] Copying .env.example to .env  --  EDIT IT to add your LLM_API_KEY.
  copy .env.example .env >nul
)

if not exist .venv (
  echo [setup] Creating virtual environment...
  python -m venv .venv
)

call .venv\Scripts\activate

echo [setup] Installing dependencies (first run may take a few minutes)...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt

echo.
echo [run] Starting server at http://localhost:8000
echo [run] Open that URL in Chrome or Edge and click "Start session".
echo.
python main.py
