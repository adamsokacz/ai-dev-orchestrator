@echo off
title Ollama Agent Worker - Advanced Launcher
echo ========================================
echo    Ollama Agent Worker - Advanced Launcher
echo ========================================
echo.

echo [1/4] Checking Python installation...
python --version > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Python is not installed or not in PATH
    echo Please install Python 3.10+ from https://python.org/
    pause
    exit /b 1
)
echo ✓ Python is installed

echo.
echo [2/4] Checking Ollama installation...
ollama --version > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Ollama is not installed
    echo Please install Ollama from https://ollama.ai/
    pause
    exit /b 1
)
echo ✓ Ollama is installed

echo.
echo [3/4] Starting Ollama server with CORS...
set OLLAMA_ORIGINS=*
start "Ollama Server" /MIN ollama serve
timeout /t 3 /nobreak > nul

echo.
echo [4/4] Starting Ollama Agent Worker GUI...
python -m app.main

echo.
echo ========================================
echo    Ollama Agent Worker Launched
echo ========================================
echo.
echo ✓ Ollama server running with CORS
echo ✓ Ollama Agent Worker GUI started
echo.
echo Instructions:
echo 1. Select your project folder
echo 2. Choose a model from the dropdown
echo 3. Click "Test Model" to verify
echo 4. Click "Start" to begin work
echo.
echo Press any key to exit this launcher...
pause > nul
