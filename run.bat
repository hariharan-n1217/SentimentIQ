@echo off
title SentimentIQ Local Server
echo ===================================================
echo       Starting SentimentIQ Application...
echo ===================================================
cd /d "%~dp0"

echo Activating Virtual Environment...
call .\venv\Scripts\activate

echo.
echo Starting Flask App on http://localhost:5000 ...
echo Press Ctrl + C to stop the server anytime.
echo.

python app.py
pause


