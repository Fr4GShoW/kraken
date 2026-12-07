@echo off
rem Kraken AI - remove autostart, AI-client registrations and shortcuts.
call "%~dp0bin\kraken.cmd" uninstall %*
if "%~1"=="" pause
