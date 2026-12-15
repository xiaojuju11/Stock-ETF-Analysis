@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto ready
where uv >nul 2>nul
if errorlevel 1 goto standard
uv venv --python 3.11 .venv
if errorlevel 1 goto failed
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
if errorlevel 1 goto failed
goto ready
:standard
where py >nul 2>nul
if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
:ready
.venv\Scripts\python.exe launch.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup failed. Check Python, dependencies and network. See README.md.
pause
exit /b 1
