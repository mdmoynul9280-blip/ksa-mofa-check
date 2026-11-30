@echo off
chcp 65001 >nul
title KSA MOFA applicant check - local
cd /d "%~dp0"

where py >nul 2>nul
if %errorlevel%==0 (
    py server.py
    goto end
)

where python >nul 2>nul
if %errorlevel%==0 (
    python server.py
    goto end
)

echo.
echo  Python is not installed.
echo  Get it from https://www.python.org/downloads/ and run this file again.
echo.

:end
echo.
pause
