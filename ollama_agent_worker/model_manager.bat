@echo off
title Model Manager - Ollama Models
echo ========================================
echo    Ollama Model Manager
echo ========================================
echo.

REM Check if Ollama is running
echo [1/4] Checking Ollama server...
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

echo.
echo [2/4] Current models installed:
echo ========================================
ollama list
echo.

echo [3/4] Available model options:
echo ========================================
echo 1. gpt-oss:20b (Default for this project)
echo 2. llama3.2 (Alternative)
echo 3. llama3.1 (Alternative)
echo 4. codellama (Code-focused)
echo 5. Custom model name
echo 6. Exit
echo.

set /p choice="Enter your choice (1-6): "

if "%choice%"=="1" (
    echo.
    echo Pulling gpt-oss:20b
    echo ========================================
    ollama pull gpt-oss:20b
    goto :end
)

if "%choice%"=="2" (
    echo.
    echo Pulling llama3.2
    echo ========================================
    ollama pull llama3.2
    goto :end
)

if "%choice%"=="3" (
    echo.
    echo Pulling llama3.1
    echo ========================================
    ollama pull llama3.1
    goto :end
)

if "%choice%"=="4" (
    echo.
    echo Pulling codellama
    echo ========================================
    ollama pull codellama
    goto :end
)

if "%choice%"=="5" (
    set /p custom_model="Enter model name: "
    echo.
    echo Pulling %custom_model%
    echo ========================================
    ollama pull %custom_model%
    goto :end
)

if "%choice%"=="6" (
    echo Exiting...
    exit /b 0
)

echo Invalid choice. Please run the script again.
pause
exit /b 1

:end
echo.
echo ========================================
echo    Model Pull Complete
echo ========================================
echo.
echo Updated model list:
ollama list
echo.
echo Press any key to exit...
pause > nul
