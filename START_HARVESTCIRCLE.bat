@echo off
title HarvestCircle launcher
cd /d "%~dp0"

echo.
echo  Starting HarvestCircle...
echo  Two black windows will open (the API and the website). Keep them open while you use the app.
echo.

if not exist ".venv\Scripts\python.exe" (
  echo  ERROR: Python environment not found in "%~dp0.venv". See README.md "Quick start".
  pause
  exit /b 1
)
if not exist "frontend\node_modules" (
  echo  First run: installing website packages, please wait...
  pushd frontend
  call npm install
  popd
)
if not exist "backend\harvestcircle.db" (
  echo  First run: creating the database and demo data...
  pushd backend
  "..\.venv\Scripts\python.exe" -m alembic upgrade head
  "..\.venv\Scripts\python.exe" -m app.seed
  popd
)

start "HarvestCircle API" /d "%~dp0backend" cmd /k ""%~dp0.venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
start "HarvestCircle Website" /d "%~dp0frontend" cmd /k "npm run dev"

echo  Waiting for the app to start...
ping -n 11 127.0.0.1 >nul
start "" "http://127.0.0.1:5173"

echo.
echo  Done! Your browser should now show HarvestCircle.
echo  If the page says "can't be reached", wait 10 seconds and press F5.
echo  To stop the app, double-click STOP_HARVESTCIRCLE.bat
echo.
pause
