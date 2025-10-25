@echo off
title Check Agent Controller Status
echo ========================================
echo    Checking Agent Controller Status
echo ========================================
echo.

echo [1/3] Checking if Agent Controller is running...
curl -s http://localhost:3000/help > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Agent Controller is not running
    echo.
    echo To start the Agent Controller:
    echo 1. Run: start_agent_controller_only.bat
    echo 2. Or run: launch_all.bat
    echo.
    pause
    exit /b 1
)
echo ✓ Agent Controller is running

echo.
echo [2/3] Testing Agent Controller endpoints...
echo Available endpoints:
curl -s http://localhost:3000/help
echo.

echo.
echo [3/3] Checking task directories...
if exist "D:\sandbox\agent_controller_gui_v1\tasks" (
    echo ✓ Tasks directory exists
    dir "D:\sandbox\agent_controller_gui_v1\tasks" /b
) else (
    echo ❌ Tasks directory not found
    echo Creating tasks directory...
    mkdir "D:\sandbox\agent_controller_gui_v1\tasks"
    echo ✓ Tasks directory created
)

echo.
echo ========================================
echo    Agent Controller Status
echo ========================================
echo.
echo ✓ Agent Controller is running on port 3000
echo ✓ Endpoints are responding
echo.
echo If workers still show 'No tasks available':
echo 1. Run: add_tasks.bat (to add sample tasks)
echo 2. Check if tasks are in the correct directory
echo 3. Restart the Agent Controller if needed
echo.
pause
