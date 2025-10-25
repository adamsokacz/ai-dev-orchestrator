@echo off
title Launch All - Ollama Agent Worker System (Advanced)
echo ========================================
echo    Launching Ollama Agent Worker System
echo ========================================
echo.

REM Check if Ollama is installed
echo [1/5] Checking Ollama installation...
ollama --version > nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Ollama is not installed or not in PATH
    echo Please install Ollama from https://ollama.ai/
    pause
    exit /b 1
)
echo ✓ Ollama is installed

REM Check if Python is available
echo [2/5] Checking Python installation...
python --version > nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.10+ from https://python.org/
    pause
    exit /b 1
)
echo ✓ Python is installed

REM Start Ollama server
echo [3/5] Starting Ollama server with CORS...
set OLLAMA_ORIGINS=*
start "Ollama Server" /MIN ollama serve
echo ✓ Ollama server starting in background
timeout /t 5 /nobreak > nul

REM Pull model if needed
echo [4/5] Ensuring gpt-oss:20b model is available...
ollama list | findstr "gpt-oss:20b" > nul 2>&1
if %errorlevel% neq 0 (
    echo.
    echo ========================================
    echo    PULLING MODEL: gpt-oss:20b
    echo ========================================
    echo This may take several minutes depending on your internet speed
    echo You will see download progress below:
    echo.
    ollama pull gpt-oss:20b
    if %errorlevel% neq 0 (
        echo.
        echo WARNING: Failed to pull gpt-oss:20b model
        echo You may need to pull it manually: ollama pull gpt-oss:20b
    ) else (
        echo.
        echo ✓ Model gpt-oss:20b is ready
    )
) else (
    echo ✓ Model gpt-oss:20b is already available
)

REM Start Agent Controller
echo [5/5] Starting Agent Controller GUI...
cd /d "D:\sandbox\agent_controller_gui_v1" 2>nul
if %errorlevel% neq 0 (
    echo WARNING: Agent Controller directory not found at D:\sandbox\agent_controller_gui_v1
    echo Please ensure the Agent Controller is in the correct location
) else (
    if exist "venv\Scripts\activate.bat" (
        echo ✓ Found virtual environment, activating it
        start "Agent Controller" cmd /k "venv\Scripts\activate.bat && python -m app.main"
    ) else (
        echo ✓ No virtual environment found, running with system Python
        start "Agent Controller" python -m app.main
    )
    echo ✓ Agent Controller GUI started
)
timeout /t 2 /nobreak > nul

REM Start Ollama Agent Worker
echo Starting Ollama Agent Worker GUI...
cd /d "D:\sandbox\ollama_agent_worker"
start "Ollama Agent Worker" python -m app.main
echo ✓ Ollama Agent Worker GUI started

echo.
echo ========================================
echo    Launch Complete!
echo ========================================
echo.
echo Components Status:
echo - Ollama Server: Running in background
echo - Agent Controller: GUI window opened
echo - Ollama Agent Worker: GUI window opened
echo.
echo Next Steps:
echo 1. Wait for both GUI windows to fully load
echo 2. In Agent Controller: Start the server
echo 3. In Ollama Agent Worker: Select project folder and click Start
echo.
echo Press any key to close this launcher...
pause > nul
