@echo off
cd /d "%~dp0"
where pythonw >nul 2>nul
if errorlevel 1 (
  echo Python 3.10+ is required: https://www.python.org
  pause
  exit /b 1
)
start "" pythonw -m historian run
