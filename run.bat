@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>&1 || (echo Please install uv first. & goto :failed)
where npm.cmd >nul 2>&1 || (echo Please install Node.js 24 first. & goto :failed)
if not exist "web\dist\index.html" goto :install
if /i "%~1"=="build" goto :install
goto :start
:install
call npm.cmd --prefix web ci --no-fund --no-audit || goto :failed
call npm.cmd --prefix web run build || goto :failed
:start
echo Open http://127.0.0.1:8107 in your browser. Press Ctrl+C to stop.
uv run --frozen --no-dev --python 3.11 python -m scripts.launch
if errorlevel 1 goto :failed
exit /b 0
:failed
pause
exit /b 1
