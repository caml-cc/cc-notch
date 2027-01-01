@echo off
rem Double-click to install or update. "install.bat remove" takes it out again. The work is done by install.ps1.
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set code=%errorlevel%
echo.
pause
exit /b %code%
