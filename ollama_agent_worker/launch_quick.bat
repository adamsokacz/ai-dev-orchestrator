@echo off
echo Quick Launch - Ollama Agent Worker System

REM Start Ollama with CORS
set OLLAMA_ORIGINS=*
start "Ollama" /MIN ollama serve

REM Wait a moment
timeout /t 3 /nobreak > nul

REM Start Agent Controller
cd /d "D:\sandbox\agent_controller_gui_v1"
if exist "venv\Scripts\activate.bat" (
    start "Controller" cmd /k "venv\Scripts\activate.bat && python -m app.main"
) else (
    start "Controller" python -m app.main
)

REM Start Agent Worker
cd /d "D:\sandbox\ollama_agent_worker"
start "Worker" python -m app.main

echo All launched! Check your taskbar for the windows.
