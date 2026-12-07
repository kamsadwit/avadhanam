@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py -3 app.py) || (python app.py)
echo.
echo The app has stopped. If you saw an error above, check that Python 3 is installed.
pause
