@echo off
rem Double-click to remove the notch and everything it saved. It asks first. The work is done by uninstall.ps1.
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1" %*
set code=%errorlevel%
echo.
pause
exit /b %code%
