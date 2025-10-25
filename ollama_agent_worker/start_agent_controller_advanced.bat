@echo off
title Agent Controller Launcher (Advanced)
echo ========================================
echo    Starting Agent Controller (Advanced)
echo ========================================
echo.

cd /d "D:\sandbox\agent_controller_gui_v1"

REM Check if directory exists
if not exist "app\main.py" (
    echo ERROR: Agent Controller not found at D:\sandbox\agent_controller_gui_v1
    echo Please ensure the Agent Controller is in the correct location
    pause
    exit /b 1
)

echo Checking for virtual environments...

REM Check for different venv names
set VENV_FOUND=0

if exist "venv\Scripts\activate.bat" (
    echo ✓ Found 'venv' virtual environment
    set VENV_PATH=venv\Scripts\activate.bat
    set VENV_FOUND=1
) else if exist "env\Scripts\activate.bat" (
    echo ✓ Found 'env' virtual environment
    set VENV_PATH=env\Scripts\activate.bat
    set VENV_FOUND=1
) else if exist ".venv\Scripts\activate.bat" (
    echo ✓ Found '.venv' virtual environment
    set VENV_PATH=.venv\Scripts\activate.bat
    set VENV_FOUND=1
) else if exist "venv\Scripts\python.exe" (
    echo ✓ Found 'venv' virtual environment (alternative)
    set VENV_PATH=venv\Scripts\activate.bat
    set VENV_FOUND=1
)

if %VENV_FOUND%==1 (
    echo.
    echo Activating virtual environment: %VENV_PATH%
    echo Starting Agent Controller...
    start "Agent Controller" cmd /k "%VENV_PATH% && python -m app.main"
    echo ✓ Agent Controller started with virtual environment
) else (
    echo.
    echo No virtual environment found, using system Python...
    echo Starting Agent Controller...
    start "Agent Controller" python -m app.main
    echo ✓ Agent Controller started with system Python
)

echo.
echo ========================================
echo    Agent Controller Status
echo ========================================
echo.
echo The Agent Controller should now be running in a new window.
echo.
echo If you see any errors:
echo 1. Check that Python is installed
echo 2. Check that all dependencies are installed
echo 3. Check the console window for specific error messages
echo.
echo Press any key to close this launcher...
pause > nul
