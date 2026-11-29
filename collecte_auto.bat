@echo off
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist candidatures mkdir candidatures
if not exist .venv\Scripts\python.exe (
  echo Lance d'abord installer.bat > candidatures\collecte_auto.log
  exit /b 1
)
.venv\Scripts\python -m src.candidatures > candidatures\collecte_auto.log 2>&1
.venv\Scripts\python -m src.collecte >> candidatures\collecte_auto.log 2>&1
.venv\Scripts\python -m src.candidatures >> candidatures\collecte_auto.log 2>&1
