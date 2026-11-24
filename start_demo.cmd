@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Missing .venv. Follow README installation instructions first.
    pause
    exit /b 1
)
echo Starting Patient Risk demo...
echo Open http://127.0.0.1:8765 when the server is ready.
echo Keep this window open. Press Ctrl+C to stop.
".venv\Scripts\python.exe" -X utf8 -u -m patient_risk.serving.app --port 8765
if errorlevel 1 pause
