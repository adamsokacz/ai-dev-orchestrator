@echo off
title Ollama Agent Worker
echo ========================================
echo    Starting Ollama Agent Worker
echo ========================================
echo.

echo [1/2] Starting Ollama server with CORS...
set OLLAMA_ORIGINS=*
start "Ollama Server" /MIN ollama serve
timeout /t 3 /nobreak > nul

echo [2/2] Starting Ollama Agent Worker GUI...
python -m app.main

echo.
echo Ollama Agent Worker has been launched.
echo.
echo Instructions:
echo 1. Select your project folder
echo 2. Choose a model from the dropdown
echo 3. Click "Test Model" to verify
echo 4. Click "Start" to begin work
echo.
pause
