@echo off
rem kraken - Kraken AI launcher (Windows). All logic lives in app\cli.py.
setlocal
set "REPO=%~dp0.."
set "VPY=%REPO%\kraken\kraken_env\Scripts\python.exe"
if not exist "%VPY%" set "VPY=%LOCALAPPDATA%\Kraken\kraken_env\Scripts\python.exe"
if exist "%VPY%" (
  "%VPY%" "%REPO%\app\cli.py" %*
  exit /b %ERRORLEVEL%
)
where py >nul 2>nul && (
  py -3 "%REPO%\app\cli.py" %*
  exit /b %ERRORLEVEL%
)
python "%REPO%\app\cli.py" %*
exit /b %ERRORLEVEL%
