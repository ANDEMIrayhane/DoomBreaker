@echo off
setlocal
if not exist ".venv\Scripts\python.exe" (
  echo Environnement Python absent. Lancez d'abord scripts\install_windows.ps1
  exit /b 1
)
.venv\Scripts\python.exe -m doombreaker.app %*
