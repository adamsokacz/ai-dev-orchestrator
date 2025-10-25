@echo off
title Diagnose Worker Issues
echo ========================================
echo    Diagnosing Worker Issues
echo ========================================
echo.

echo [1/5] Checking Ollama Agent Worker status...
tasklist /FI "IMAGENAME eq python.exe" | findstr "python.exe" > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ Python processes running (likely Ollama Agent Worker)
) else (
    echo ❌ No Python processes found
    echo Please start the Ollama Agent Worker
)

echo.
echo [2/5] Checking Agent Controller status...
curl -s http://localhost:3000/help > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Agent Controller is not running
    echo.
    echo SOLUTION: Start the Agent Controller
    echo Run: start_agent_controller_only.bat
    echo Or run: launch_all.bat
    echo.
) else (
    echo ✓ Agent Controller is running
    echo Available endpoints:
    curl -s http://localhost:3000/help
    echo.
)

echo.
echo [3/5] Checking Ollama server status...
curl -s http://localhost:11434/api/tags > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Ollama server is not running
    echo.
    echo SOLUTION: Start Ollama server
    echo Run: ollama serve
    echo.
) else (
    echo ✓ Ollama server is running
)

echo.
echo [4/5] Checking task directories...
if exist "D:\sandbox\agent_controller_gui_v1\tasks" (
    echo ✓ Tasks directory exists
    echo Files in tasks directory:
    dir "D:\sandbox\agent_controller_gui_v1\tasks" /b 2>nul
    if %errorlevel% neq 0 (
        echo (No files found)
    )
) else (
    echo ❌ Tasks directory not found
    echo.
    echo SOLUTION: Create tasks directory and add sample tasks
    echo Run: add_tasks.bat
    echo.
)

echo.
echo [5/5] Checking for common issues...
echo.
echo Common issues and solutions:
echo.
echo 1. "No tasks available" - No tasks in Agent Controller
echo    SOLUTION: Run add_tasks.bat
echo.
echo 2. "Agent Manager connect failed" - Agent Controller not running
echo    SOLUTION: Run start_agent_controller_only.bat
echo.
echo 3. "Ollama error" - Ollama server not running
echo    SOLUTION: Run ollama serve
echo.
echo 4. "No models found" - No Ollama models available
echo    SOLUTION: Run ollama pull gpt-oss:20b
echo.
echo ========================================
echo    Diagnosis Complete
echo ========================================
echo.
echo If issues persist, try:
echo 1. Restart all components: launch_all.bat
echo 2. Add sample tasks: add_tasks.bat
echo 3. Check logs in the Ollama Agent Worker GUI
echo.
pause
