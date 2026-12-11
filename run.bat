@echo off
rem Run telegram-lead-alert-bot from this checkout, no install needed.
rem Usage: run.bat demo   |   run.bat --help   |   run.bat import examples\sample_leads.csv --db leads.db
setlocal

set "SCRIPT_DIR=%~dp0"
set "PYTHONPATH=%SCRIPT_DIR%src;%PYTHONPATH%"

where py >nul 2>nul
if %ERRORLEVEL%==0 (
    py -3 -m telegram_lead_alert_bot %*
) else (
    python -m telegram_lead_alert_bot %*
)
exit /b %ERRORLEVEL%
