@echo off
rem Sandys Voice Box setup - IN TESTING (v0.1)
cd /d "%~dp0"
echo Sandys Voice Box setup (in testing)
echo.
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.11 from https://www.python.org/downloads/
  echo Tick "Add python.exe to PATH" during install, then run this again.
  pause
  exit /b 1
)
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
echo.
echo The voice engine (Chatterbox + PyTorch) is a big one-time download, several GB.
set /p ENGINE=Install the voice engine now? [y/N] 
if /i "%ENGINE%"=="y" (
  python -m pip install -r requirements-engine.txt
) else (
  echo Skipped. The app will open, but Generate will explain this step until the engine is installed.
)
echo.
echo Done. Start the app with run_windows.bat
pause
