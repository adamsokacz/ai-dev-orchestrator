@echo off
echo Setting up Ollama Agent Worker...

echo.
echo 1. Installing Python dependencies...
pip install -r requirements.txt

echo.
echo 2. Checking Ollama installation...
ollama --version
if %errorlevel% neq 0 (
    echo ERROR: Ollama is not installed or not in PATH
    echo Please install Ollama from https://ollama.ai/
    pause
    exit /b 1
)

echo.
echo 3. Starting Ollama server with CORS enabled...
set OLLAMA_ORIGINS=*
start "Ollama Server" ollama serve

echo.
echo 4. Waiting for Ollama to start...
timeout /t 5 /nobreak > nul

echo.
echo 5. Pulling required model...
ollama pull gpt-oss:20b

echo.
echo 6. Setup complete! You can now run the application.
echo.
echo To start the application, run: python -m app.main
echo.
pause
