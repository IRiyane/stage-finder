@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File planifier_collecte.ps1
if not "%errorlevel%"=="0" echo Echec : la tache n'a pas ete creee.
echo.
echo Pour la supprimer : schtasks /Delete /TN "Stage Finder - collecte" /F
pause
