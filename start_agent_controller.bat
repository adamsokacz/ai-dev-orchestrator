@echo off
echo Starting Agent Controller with Integrated Ollama Support...
echo.

REM Change to the agent controller directory
cd /d "%~dp0agent_controller_gui_v1"

REM Check if virtual environment exists
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo Failed to create virtual environment
        pause
        exit /b 1
    )
)

REM Activate virtual environment
echo Activating virtual environment...
call venv\Scripts\activate.bat

REM Install requirements if needed
echo Installing requirements...
pip install -r requirements.txt

REM Start the application
echo Starting Agent Controller GUI...
echo.
echo Instructions:
echo 1. Select a project folder
echo 2. Start the server
echo 3. Click "Start Ollama" to start Ollama and load models
echo 4. Select a model from the dropdown
echo 5. Click "Start Swarm" to launch multiple agent windows
echo.
python -m app.main

pause
