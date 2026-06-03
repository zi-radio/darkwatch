@echo off
cd /d "%~dp0"
echo ========================================
echo  DarkWatch - Threat Graph OSINT Platform
echo ========================================
echo.
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)
call .\venv\Scripts\activate.bat
echo Installing dependencies...
pip install -r requirements.txt --quiet
echo Starting DarkWatch...
python main.py
pause
