@echo off
cd /d "%~dp0"
echo ========================================================
echo           SkinSense AI Full-Stack Launcher
echo ========================================================
echo.
echo [1/2] Starting Python FastAPI Backend on http://127.0.0.1:8000 ...
start "SkinSense Backend (FastAPI)" cmd /k ".\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"

echo [2/2] Starting Vite Frontend on http://localhost:5173 ...
start "SkinSense Frontend (Vite)" cmd /k "npm run dev"

echo.
echo ========================================================
echo  All services launched!
echo  Open http://localhost:5173 in your browser.
echo ========================================================

