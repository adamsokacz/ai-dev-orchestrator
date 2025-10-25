@echo off
title Launch All - Ollama Agent Worker System
echo ========================================
echo    Launching Ollama Agent Worker System
echo ========================================
echo.

echo [1/4] Starting Ollama server with CORS...
set OLLAMA_ORIGINS=*
start "Ollama Server" /MIN ollama serve
timeout /t 3 /nobreak > nul

echo [2/4] Checking and pulling gpt-oss:20b model
ollama list | findstr "gpt-oss:20b" > nul 2>&1
if %errorlevel% neq 0 (
    echo Model not found, pulling gpt-oss:20b (this may take several minutes)
    ollama pull gpt-oss:20b
    echo Model pull completed
) else (
    echo Model gpt-oss:20b already available
)

echo [3/4] Starting Agent Controller GUI...
cd /d "D:\sandbox\agent_controller_gui_v1"
if exist "venv\Scripts\activate.bat" (
    start "Agent Controller" cmd /k "venv\Scripts\activate.bat && python -m app.main"
) else (
    start "Agent Controller" python -m app.main
)
timeout /t 2 /nobreak > nul

echo [4/4] Starting Ollama Agent Worker GUI...
cd /d "D:\sandbox\ollama_agent_worker"
start "Ollama Agent Worker" python -m app.main

echo.
echo ========================================
echo    All components launched successfully!
echo ========================================
echo.
echo Components running:
echo - Ollama Server (background)
echo - Agent Controller GUI
echo - Ollama Agent Worker GUI
echo.
echo In the Ollama Agent Worker:
echo 1. Select your project folder
echo 2. Choose a model from the dropdown
echo 3. Click "Test Model" to verify
echo 4. Click "Start" to begin work
echo.
echo Press any key to exit this launcher...
pause > nul
