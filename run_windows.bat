@echo off
rem Sandys Voice Box - IN TESTING (v0.1)
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (
  .venv\Scripts\python.exe main.py
) else (
  python main.py
)
pause
