@echo off
cd /d "%~dp0"
echo Starting Daily Expense Calculator...
start "" http://127.0.0.1:8000
python app.py
if errorlevel 1 (
    python3 app.py
)
pause
