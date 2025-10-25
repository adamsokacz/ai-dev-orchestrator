@echo off
title Agent Controller Launcher
echo ========================================
echo    Starting Agent Controller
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

REM Check for virtual environment
if exist "venv\Scripts\activate.bat" (
    echo Found virtual environment, activating it...
    echo Starting Agent Controller with venv...
    start "Agent Controller" cmd /k "venv\Scripts\activate.bat && python -m app.main"
    echo ✓ Agent Controller started with virtual environment
) else (
    echo No virtual environment found, using system Python...
    echo Starting Agent Controller with system Python...
    start "Agent Controller" python -m app.main
    echo ✓ Agent Controller started with system Python
)

echo.
echo Agent Controller should now be running in a new window.
echo If it doesn't start, check the console window for error messages.
echo.
pause
