@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Lance d'abord installer.bat
  pause
  exit /b 1
)
start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000"
.venv\Scripts\python -m uvicorn src.app:app --reload --host 127.0.0.1 --port 8000
pause
