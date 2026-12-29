@echo off
cd /d "%~dp0"
py -3.12 --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 is required. Install it from https://www.python.org/downloads/
  pause
  exit /b 1
)
py -3.12 start.py
if errorlevel 1 pause
