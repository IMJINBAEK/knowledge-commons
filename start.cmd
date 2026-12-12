@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto setup
if not exist "dist\index.html" goto setup
if not defined COMMONS_DATABASE_URL (
    ".venv\Scripts\python.exe" local_db.py
    if errorlevel 1 goto failed
)
echo http://127.0.0.1:8765/
".venv\Scripts\python.exe" -m uvicorn app:app --host 127.0.0.1 --port 8765
if errorlevel 1 goto failed
exit /b 0
:setup
echo Run the setup steps in README.md in this directory first.
:failed
pause
exit /b 1
