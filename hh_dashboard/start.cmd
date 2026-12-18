@echo off
setlocal
cd /d "%~dp0.."
set "PYTHON=%LOCALAPPDATA%\Python\pythoncore-3.12-64\python.exe"
if exist ".venv\Scripts\python.exe" goto deps
if exist "%PYTHON%" (
  "%PYTHON%" -m venv .venv
) else (
  py -3.12 -m venv .venv
)
if errorlevel 1 goto failed
:deps
set "PYTHON=%CD%\.venv\Scripts\python.exe"
"%PYTHON%" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:run
"%PYTHON%" main.py
if not errorlevel 1 exit /b 0
:failed
echo Check Python 3.12 and internet connection. Offline report: hh_dashboard/report.html
pause
exit /b 1
