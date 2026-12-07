@echo off
rem Kraken AI - Windows installer. Double-click me.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" %*
set RC=%ERRORLEVEL%
echo.
if "%~1"=="" pause
exit /b %RC%
