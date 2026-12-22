@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0scripts\desktop.ps1" -Action Install
if errorlevel 1 (
  echo Installation or startup failed. Read the error above.
  pause
  exit /b 1
)
