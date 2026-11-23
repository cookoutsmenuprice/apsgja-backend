#!/bin/bash
# APSGJA Gold & Silver Rate Backend - Launcher (Linux / Mac)
# Port 8003 (8000 = Video Downloader, 8001 = voice backend, 8002 = gas/wasa)
set -e
cd "$(dirname "$0")"

if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 nahi mila."
  exit 1
fi

python3 -c "import fastapi, uvicorn, requests, bs4" 2>/dev/null || {
  echo "Packages install ho rahe hain (pehli dafa, internet chahiye) ..."
  python3 -m pip install -r requirements.txt
}

echo "Starting APSGJA Rates backend ..."
echo "Server: http://127.0.0.1:8003  (rates: /rates, health: /health)"
echo "Band karne ke liye CTRL+C dabao."
exec python3 -m uvicorn server:app --host 127.0.0.1 --port 8003
