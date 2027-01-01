@echo off
cd /d "%~dp0"
echo Installation de Stage Finder...
python --version >nul 2>&1
if errorlevel 1 (
  echo Python est introuvable. Installe-le depuis python.org en cochant Add python.exe to PATH.
  pause
  exit /b 1
)
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1
.venv\Scripts\python -m src.modele
if errorlevel 1 echo Mode texte actif. Relancer l'installation pour activer E5.
echo.
echo Installation terminee. Lance le site avec lancer.bat
pause
