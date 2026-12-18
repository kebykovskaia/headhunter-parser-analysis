@echo off
setlocal
cd /d "%~dp0.."
set "PATH=%LOCALAPPDATA%\Programs\DockerDesktop\resources\bin;%ProgramFiles%\Docker\Docker\resources\bin;%PATH%"
if /i "%~1"=="check" goto check
echo Please keep this window open until the browser opens or an error appears.
set "CHECK_FILE=%~f0"
powershell.exe -NoProfile -Command "& $env:CHECK_FILE check 2>&1 | ForEach-Object { $_.ToString() } | Tee-Object -FilePath docker-check.log; exit $LASTEXITCODE"
if errorlevel 1 (
  echo Check failed. See docker-check.log
  pause
  exit /b 1
)
start "" http://127.0.0.1:8501/
exit /b 0

:check
echo [1/4] Checking Docker Desktop...
docker version || exit /b 1
docker compose config --quiet || exit /b 1
echo [2/4] Building and starting the container. Exporting layers may take several minutes.
set "BUILDKIT_PROGRESS=plain"
docker compose up --build -d --wait --wait-timeout 120 || exit /b 1
docker compose ps || exit /b 1
echo [3/4] Testing parser, analytics and dashboard...
docker compose exec -T dashboard python -m pytest -q hh_dashboard/test_pipeline.py || exit /b 1
if exist hh_dashboard\vacancies.json docker compose exec -T dashboard python -c "from streamlit.testing.v1 import AppTest; app=AppTest.from_file('hh_dashboard/app.py',default_timeout=60).run(); assert not app.exception and not app.metric; app.radio[0].set_value(app.radio[0].options[-1]).run(); assert not app.exception and len(app.tabs)==4; print('Dashboard OK:', [m.value for m in app.metric]); assert app.toggle[0].value; app.toggle[0].set_value(False).run(); assert not app.exception and len(app.tabs)==4; print('Automatic mode OK')" || exit /b 1
echo [4/4] Checking the local web address...
curl.exe --noproxy localhost,127.0.0.1 --max-time 10 -fsS http://127.0.0.1:8501/_stcore/health || exit /b 1
echo.
echo Docker check OK
exit /b 0
