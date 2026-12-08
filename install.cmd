@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
where py >nul 2>nul
if errorlevel 1 goto use_python
py -3 -m venv .venv
if not errorlevel 1 goto install
:use_python
where python >nul 2>nul
if errorlevel 1 goto missing
python -m venv .venv
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Installed. Double-click start.cmd to open Eye Guard.
pause
exit /b 0
:missing
echo Python was not found. Install 64-bit Python 3.11 or 3.13 first.
echo https://www.python.org/downloads/windows/
pause
exit /b 1
:failed
echo Installation failed. See the error above and README.md.
pause
exit /b 1
