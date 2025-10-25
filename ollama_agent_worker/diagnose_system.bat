@echo off
title System Diagnostics - Ollama Agent Worker
echo ========================================
echo    System Diagnostics
echo ========================================
echo.

echo [1/6] Checking Ollama server...
curl -s http://localhost:11434/api/tags > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ Ollama server is running
    echo Available models:
    ollama list
) else (
    echo ✗ Ollama server is NOT running
    echo Please start Ollama: ollama serve
)
echo.

echo [2/6] Checking Agent Controller...
curl -s http://localhost:3000/help > nul 2>&1
if %errorlevel% equ 0 (
    echo ✓ Agent Controller is running
    echo Agent Controller endpoints:
    curl -s http://localhost:3000/help
) else (
    echo ✗ Agent Controller is NOT running
    echo Please start the Agent Controller GUI
)
echo.

echo [3/6] Checking task directories...
if exist "D:\sandbox\sandbox\agent\tasks" (
    echo ✓ Tasks directory exists
    echo Task files:
    dir "D:\sandbox\sandbox\agent\tasks" /b
) else (
    echo ✗ Tasks directory not found
    echo Expected: D:\sandbox\sandbox\agent\tasks
)
echo.

echo [4/6] Checking in_progress directory...
if exist "D:\sandbox\sandbox\agent\in_progress" (
    echo ✓ In-progress directory exists
    echo In-progress files:
    dir "D:\sandbox\sandbox\agent\in_progress" /b
) else (
    echo ✗ In-progress directory not found
)
echo.

echo [5/6] Checking in_review directory...
if exist "D:\sandbox\sandbox\agent\in_review" (
    echo ✓ In-review directory exists
    echo In-review files:
    dir "D:\sandbox\sandbox\agent\in_review" /b
) else (
    echo ✗ In-review directory not found
)
echo.

echo [6/6] Checking Python dependencies...
python -c "import yaml; print('✓ PyYAML is installed')" 2>nul
if %errorlevel% neq 0 (
    echo ✗ PyYAML is NOT installed
    echo Please run: pip install PyYAML==6.0.1
) else (
    echo ✓ PyYAML is installed
)
echo.

echo ========================================
echo    Diagnostic Complete
echo ========================================
echo.
echo Next steps:
echo 1. Start Ollama: ollama serve
echo 2. Start Agent Controller GUI
echo 3. Add tasks to D:\sandbox\sandbox\agent\tasks\
echo 4. Run Ollama Agent Worker
echo.
pause
