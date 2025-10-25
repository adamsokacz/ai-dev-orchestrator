@echo off
title Test Model Selection
echo ========================================
echo    Testing Ollama Model Selection
echo ========================================
echo.

echo [1/3] Checking Ollama installation...
ollama --version > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Ollama is not installed
    echo Please install Ollama from https://ollama.ai/
    pause
    exit /b 1
)
echo ✓ Ollama is installed

echo.
echo [2/3] Starting Ollama server...
set OLLAMA_ORIGINS=*
start "Ollama Server" /MIN ollama serve
timeout /t 3 /nobreak > nul

echo.
echo [3/3] Testing model selection...
python test_model_selection.py

echo.
echo ========================================
echo    Test Complete
echo ========================================
echo.
echo If tests passed, you can now:
echo 1. Run the Ollama Agent Worker GUI
echo 2. Select a model from the dropdown
echo 3. Test the model before starting work
echo.
pause
