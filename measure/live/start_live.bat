@echo off
cd /d "%~dp0..\.."
start "" msedge "http://127.0.0.1:8770/live/"
.venv\Scripts\python.exe -X utf8 measure\live\server.py
pause
