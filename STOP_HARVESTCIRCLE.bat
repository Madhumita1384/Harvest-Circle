@echo off
echo Stopping HarvestCircle...
powershell -NoProfile -Command "foreach ($p in 8000,5173) { Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue } }"
taskkill /fi "WINDOWTITLE eq HarvestCircle API*" /f >nul 2>&1
taskkill /fi "WINDOWTITLE eq HarvestCircle Website*" /f >nul 2>&1
echo Stopped. This window will close by itself.
ping -n 3 127.0.0.1 >nul
