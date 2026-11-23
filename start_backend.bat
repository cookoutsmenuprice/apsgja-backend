@echo off
REM ============================================================
REM  APSGJA Gold & Silver Rate Backend - Launcher
REM
REM  Port 8003 is liye, kyunke Video Downloader backend pehle se
REM  port 8000 par, voice backend 8001 par aur gas/wasa backend
REM  8002 par chalta hai - charon ek hi port par nahi chal sakte.
REM
REM  Ye server Dunya News se aaj ka APSGJA rate parh kar Tax
REM  Calculator file ko deta hai. File kholne se pehle ye window
REM  chalne do. Band karne ke liye CTRL+C dabao.
REM ============================================================

REM --- 1. Python dhoondo ---
where python >nul 2>nul
if %errorlevel% neq 0 (
  echo.
  echo ERROR: Python nahi mila. Pehle python.org se Python install karo.
  echo Install karte waqt "Add python.exe to PATH" par tick lagana.
  echo.
  pause
  exit /b 1
)

REM --- 2. Is folder me jao ---
cd /d "%~dp0"

REM --- 3. Packages check karo (pehli dafa install honge) ---
python -c "import fastapi, uvicorn, requests, bs4" >nul 2>nul
if %errorlevel% neq 0 (
  echo.
  echo Packages install ho rahe hain (pehli dafa, internet chahiye) ...
  echo.
  python -m pip install -r requirements.txt
  if %errorlevel% neq 0 (
    echo.
    echo ERROR: Packages install nahi hue. Internet check karo aur dobara chalao.
    echo.
    pause
    exit /b 1
  )
)

REM --- 4. Server start karo ---
echo.
echo Starting APSGJA Rates backend ...
echo Server: http://127.0.0.1:8003  (rates: /rates, health: /health)
echo Pehle ye window chalne do, phir Tax Calculator file kholo.
echo Band karne ke liye is window me CTRL+C dabao.
echo.
python -m uvicorn server:app --host 127.0.0.1 --port 8003 >> backend_log.txt 2>&1
echo.
echo Server band ho gaya ya start nahi hua. Upar error dekho.
echo Poora error backend_log.txt me bhi hai.
echo.
pause
