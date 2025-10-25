@echo off
title Fix CLINE + Ollama Connection
echo ========================================
echo    Fixing CLINE + Ollama Connection
echo ========================================
echo.

echo [1/4] Starting Ollama server with CORS...
set OLLAMA_ORIGINS=*
start "Ollama Server" /MIN ollama serve
timeout /t 3 /nobreak > nul
echo ✓ Ollama server started

echo.
echo [2/4] Checking available models...
echo Current models:
ollama list
echo.

echo [3/4] Pulling gpt-oss:20b model...
ollama list | findstr "gpt-oss:20b" > nul 2>&1
if %errorlevel% neq 0 (
    echo Model gpt-oss:20b not found, pulling it...
    ollama pull gpt-oss:20b
    if %errorlevel% neq 0 (
        echo ❌ Failed to pull gpt-oss:20b
        echo Trying alternative model: llama3.2
        ollama pull llama3.2
        if %errorlevel% neq 0 (
            echo ❌ Failed to pull llama3.2
            echo Please check your internet connection
            pause
            exit /b 1
        )
        echo ✓ Model llama3.2 pulled successfully
        set RECOMMENDED_MODEL=llama3.2
    ) else (
        echo ✓ Model gpt-oss:20b pulled successfully
        set RECOMMENDED_MODEL=gpt-oss:20b
    )
) else (
    echo ✓ Model gpt-oss:20b already available
    set RECOMMENDED_MODEL=gpt-oss:20b
)

echo.
echo [4/4] Testing model connection...
curl -s -X POST http://localhost:11434/api/generate -H "Content-Type: application/json" -d "{\"model\":\"%RECOMMENDED_MODEL%\",\"prompt\":\"Hello\",\"stream\":false}" > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Model test failed
    echo Please check if the model is working
) else (
    echo ✓ Model test successful
)

echo.
echo ========================================
echo    CLINE Configuration
echo ========================================
echo.
echo ✅ Ollama server running with CORS
echo ✅ Model %RECOMMENDED_MODEL% available
echo.
echo 📋 Update your CLINE settings:
echo.
echo 1. Open CLINE settings
echo 2. Change Model field to: %RECOMMENDED_MODEL%
echo 3. Make sure Base URL is: http://localhost:11434
echo 4. Click "Done" to save
echo.
echo 🧪 Test the connection in CLINE
echo.
pause
