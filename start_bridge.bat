@echo off
title Antigravity Premiere AI Bridge (127.0.0.1:8765)
cd /d "%~dp0"
echo ========================================================
echo   Antigravity Premiere Pro AI Bridge - Port 8765
echo   Giu cua so nay mo khi lam viec voi Premiere Pro
echo ========================================================
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m uvicorn backend.server:app --host 127.0.0.1 --port 8765
) else (
  python -m uvicorn backend.server:app --host 127.0.0.1 --port 8765
)
pause
