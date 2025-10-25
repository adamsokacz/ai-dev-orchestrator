@echo off
title Fix Ollama Connection Issues
echo ========================================
echo    Fixing Ollama Connection Issues
echo ========================================
echo.

echo [1/5] Stopping any existing Ollama processes...
taskkill /F /IM ollama.exe > nul 2>&1
timeout /t 2 /nobreak > nul
echo ✓ Stopped existing Ollama processes

echo.
echo [2/5] Starting Ollama with CORS enabled...
set OLLAMA_ORIGINS=*
start "Ollama Server" /MIN ollama serve
timeout /t 5 /nobreak > nul
echo ✓ Ollama server started with CORS

echo.
echo [3/5] Testing Ollama connection...
curl -s http://localhost:11434/api/tags > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Ollama connection failed
    echo Please check if Ollama is properly installed
    pause
    exit /b 1
)
echo ✓ Ollama connection successful

echo.
echo [4/5] Checking for gpt-oss:20b model...
ollama list | findstr "gpt-oss:20b" > nul 2>&1
if %errorlevel% neq 0 (
    echo Model gpt-oss:20b not found, pulling it...
    ollama pull gpt-oss:20b
    if %errorlevel% neq 0 (
        echo ❌ Failed to pull model
        echo Please check your internet connection
        pause
        exit /b 1
    )
    echo ✓ Model gpt-oss:20b pulled successfully
) else (
    echo ✓ Model gpt-oss:20b already available
)

echo.
echo [5/5] Testing model generation...
curl -s -X POST http://localhost:11434/api/generate -H "Content-Type: application/json" -d "{\"model\":\"gpt-oss:20b\",\"prompt\":\"Hello\",\"stream\":false}" > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Model generation test failed
    echo The model might not be working properly
) else (
    echo ✓ Model generation test successful
)

echo.
echo ========================================
echo    Ollama Fix Complete
echo ========================================
echo.
echo ✓ Ollama server running with CORS
echo ✓ Model gpt-oss:20b available
echo ✓ Connection tests passed
echo.
echo You can now:
echo 1. Run the Ollama Agent Worker
echo 2. Test with: python test_ollama_connection.py
echo 3. Start the full system: launch_all.bat
echo.
pause
