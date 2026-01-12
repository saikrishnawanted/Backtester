@echo off
echo ==========================================
echo Starting Nifty Option Backtest Platform...
echo ==========================================

echo [1/3] Starting Backend Server (Port 8000)...
start "Backend API" cmd /k "call ..\pyenv\Scripts\activate && cd backend && python -m uvicorn main:app --reload --port 8000"

echo [2/3] Starting Frontend Server (Port 5173)...
start "Frontend UI" cmd /k "cd frontend && npm run dev"

echo [3/3] Waiting for services to initialize...
timeout /t 5 >nul

echo Opening App in Default Browser...
start http://localhost:5173

echo.
echo ==========================================
echo Platform is running!
echo Backend:  http://localhost:8000
echo Frontend: http://localhost:5173
echo ==========================================
pause
