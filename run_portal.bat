@echo off
rem Double-click to set up (first time only) and start the portal.
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
python -m venv .venv
if errorlevel 1 goto nopython
:install
".venv\Scripts\python.exe" -c "import flask, PIL" 2>nul
if not errorlevel 1 goto start
echo Installing libraries. Please wait...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
:start
".venv\Scripts\python.exe" app.py
if errorlevel 1 goto failed
exit /b 0
:nopython
echo Python was not found. Install it from python.org and tick "Add python.exe to PATH".
pause
exit /b 1
:failed
echo Something went wrong. Read the message above.
pause
exit /b 1
