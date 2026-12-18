@echo off
cd /d "%~dp0.."
if exist "%LOCALAPPDATA%\Python\pythoncore-3.12-64\python.exe" (
  "%LOCALAPPDATA%\Python\pythoncore-3.12-64\python.exe" -m hh_dashboard.offline
) else (
  py -3.12 -m hh_dashboard.offline
)
if errorlevel 1 pause
