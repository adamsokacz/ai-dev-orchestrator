@echo off
title Model Puller - gpt-oss:20b
echo ========================================
echo    Pulling Model: gpt-oss:20b
echo ========================================
echo.

REM Check if Ollama is running
echo [1/3] Checking Ollama server...
curl -s http://localhost:11434/api/tags > nul 2>&1
if %errorlevel% neq 0 (
    echo Starting Ollama server...
    set OLLAMA_ORIGINS=*
    start "Ollama Server" /MIN ollama serve
    echo Waiting for Ollama to start...
    timeout /t 5 /nobreak > nul
) else (
    echo ✓ Ollama server is running
)

REM Check if model already exists
echo [2/3] Checking if model already exists...
ollama list | findstr "gpt-oss:20b" > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ Model gpt-oss:20b is already available
    echo.
    echo Model details:
    ollama list | findstr "gpt-oss:20b"
    echo.
    pause
    exit /b 0
)

REM Pull the model with progress
echo [3/3] Pulling gpt-oss:20b model
echo.
echo ========================================
echo    DOWNLOAD PROGRESS
echo ========================================
echo This may take several minutes depending on your internet speed
echo You will see real-time download progress below:
echo.
echo Starting download
echo.

ollama pull gpt-oss:20b

echo.
echo ========================================
echo    DOWNLOAD COMPLETE
echo ========================================
echo.

REM Verify the model was pulled successfully
ollama list | findstr "gpt-oss:20b" > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ Model gpt-oss:20b successfully downloaded and ready to use!
    echo.
    echo Model details:
    ollama list | findstr "gpt-oss:20b"
) else (
    echo ✗ ERROR: Model download failed
    echo Please try running: ollama pull gpt-oss:20b
)

echo.
echo Press any key to exit...
pause > nul
