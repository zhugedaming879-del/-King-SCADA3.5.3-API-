@echo off
setlocal
cd /d "%~dp0"
if "%SERVER_PORT%"=="" set SERVER_PORT=18001
python web\backend\main.py
pause
