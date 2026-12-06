@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %errorlevel%==0 (py -3 mil_razones.py) else (python mil_razones.py)
pause
