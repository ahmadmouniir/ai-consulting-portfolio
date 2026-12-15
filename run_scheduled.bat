@echo off
REM Starter file for Windows Task Scheduler: runs the weekly report pipeline.

REM Python's real address. If you upgrade Python, update this line only.
set PYTHON=C:\Users\ahmad\AppData\Local\Python\pythoncore-3.15-64\python.exe

REM Make Python write symbols like the minus sign safely into the log file.
set PYTHONUTF8=1

REM Go to the project folder (the folder this file sits in).
cd /d "%~dp0"

if not exist logs mkdir logs

echo ================================================== >> logs\scheduled_runs.log
echo Run started %date% %time% >> logs\scheduled_runs.log
"%PYTHON%" run_weekly_report.py %* >> logs\scheduled_runs.log 2>&1
set RESULT=%errorlevel%
echo Run finished %date% %time% with exit code %RESULT% >> logs\scheduled_runs.log
exit /b %RESULT%