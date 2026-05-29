#!/usr/bin/env bash
# ----------------------------------------------------------
# Voice Interview Coach - one-click dev launcher (Linux/Mac/JarvisLabs)
# ----------------------------------------------------------
set -e

cd "$(dirname "$0")/backend"

if [ ! -f .env ]; then
  echo "[setup] Copying .env.example to .env  --  EDIT IT to add your LLM_API_KEY."
  cp .env.example .env
fi

if [ ! -d .venv ]; then
  echo "[setup] Creating virtual environment..."
  python3 -m venv .venv
fi

# shellcheck disable=SC1091
source .venv/bin/activate

echo "[setup] Installing dependencies (first run may take a few minutes)..."
pip install --upgrade pip >/dev/null
pip install -r requirements.txt

echo
echo "[run] Starting server at http://localhost:8000"
echo "[run] Open that URL in your browser and click \"Start session\"."
echo
python main.py
