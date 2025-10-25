@echo off
title Start Agent Controller Only
echo ========================================
echo    Starting Agent Controller
echo ========================================
echo.

echo [1/3] Checking Agent Controller directory...
cd /d "D:\sandbox\agent_controller_gui_v1"
if not exist "app\main.py" (
    echo ERROR: Agent Controller not found at D:\sandbox\agent_controller_gui_v1
    echo Please ensure the Agent Controller is in the correct location
    pause
    exit /b 1
)
echo ✓ Agent Controller found

echo [2/3] Starting Agent Controller with virtual environment...
if exist "venv\Scripts\activate.bat" (
    echo ✓ Found virtual environment, activating it
    start "Agent Controller" cmd /k "venv\Scripts\activate.bat && python -m app.main"
    echo ✓ Agent Controller started with virtual environment
) else (
    echo ✓ No virtual environment found, using system Python
    start "Agent Controller" python -m app.main
    echo ✓ Agent Controller started with system Python
)

echo [3/3] Waiting for Agent Controller to start...
timeout /t 5 /nobreak > nul

echo.
echo ========================================
echo    Agent Controller Status
echo ========================================
echo.
echo Testing Agent Controller connection...
curl -s http://localhost:3000/help > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ Agent Controller is running and responding
    echo.
    echo Available endpoints:
    curl -s http://localhost:3000/help
) else (
    echo ✗ Agent Controller is not responding
    echo Please check the Agent Controller window for errors
)

echo.
echo ========================================
echo    Next Steps
echo ========================================
echo.
echo 1. If Agent Controller is running, you can now:
echo    - Run add_sample_tasks.bat to add tasks
echo    - Start Ollama Agent Worker
echo.
echo 2. If Agent Controller is not running:
echo    - Check the Agent Controller window for error messages
echo    - Ensure all dependencies are installed
echo    - Try running: pip install -r requirements.txt
echo.
pause
