@echo off
title Check Available Ollama Models
echo ========================================
echo    Available Ollama Models
echo ========================================
echo.

echo [1/3] Starting Ollama server...
set OLLAMA_ORIGINS=*
start "Ollama Server" /MIN ollama serve
timeout /t 3 /nobreak > nul

echo [2/3] Listing available models...
ollama list

echo.
echo [3/3] Testing model availability...
echo.
echo Testing gpt-oss:20b...
ollama list | findstr "gpt-oss:20b" > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ gpt-oss:20b is available
) else (
    echo ❌ gpt-oss:20b not found
    echo To install: ollama pull gpt-oss:20b
)

echo.
echo Testing llama3.2...
ollama list | findstr "llama3.2" > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ llama3.2 is available
) else (
    echo ❌ llama3.2 not found
    echo To install: ollama pull llama3.2
)

echo.
echo Testing gemma3:latest...
ollama list | findstr "gemma3:latest" > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ gemma3:latest is available
) else (
    echo ❌ gemma3:latest not found
    echo To install: ollama pull gemma3:latest
)

echo.
echo ========================================
echo    CLINE Configuration
echo ========================================
echo.
echo Use one of the available models above in CLINE:
echo 1. Open CLINE settings
echo 2. Change Model field to an available model
echo 3. Make sure Base URL is: http://localhost:11434
echo 4. Click "Done" to save
echo.
pause
