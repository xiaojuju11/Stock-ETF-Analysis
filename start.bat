@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto create_env
".venv\Scripts\python.exe" -c "import uvicorn, fastapi, pandas, sklearn, plotly, docx, openpyxl, akshare, argon2, cryptography" >nul 2>nul
if not errorlevel 1 goto ready
echo Existing .venv is missing required packages; retrying dependency install...
goto install_deps
:create_env
where uv >nul 2>nul
if errorlevel 1 goto standard_env
uv venv --python 3.11 .venv
if errorlevel 1 goto failed
goto install_deps
:standard_env
where py >nul 2>nul
if errorlevel 1 goto fallback_python
py -3.11 -m venv .venv >nul 2>nul
if not errorlevel 1 goto install_deps
py -3 -m venv .venv
if errorlevel 1 goto failed
goto install_deps
:fallback_python
python -m venv .venv
if errorlevel 1 goto failed
:install_deps
where uv >nul 2>nul
if errorlevel 1 goto pip_install
uv pip install --python ".venv\Scripts\python.exe" -r requirements.txt
if errorlevel 1 goto failed
goto verify_deps
:pip_install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:verify_deps
".venv\Scripts\python.exe" -c "import uvicorn, fastapi, pandas, sklearn, plotly, docx, openpyxl, akshare, argon2, cryptography" >nul 2>nul
if errorlevel 1 goto failed
:ready
".venv\Scripts\python.exe" launch.py %*
if errorlevel 1 goto failed
exit /b 0
:failed
echo Setup failed. Check Python, dependencies and network. See README.md.
pause
exit /b 1
