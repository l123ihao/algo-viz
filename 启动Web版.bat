@echo off
cd /d "%~dp0"

python "web_server.py"
if not errorlevel 1 goto end

py -3 "web_server.py"
if not errorlevel 1 goto end

echo.
echo [Error] Python not found.
echo Please install Python 3 and check "Add Python to PATH" during install.
echo Download: https://www.python.org/downloads/
pause
:end
