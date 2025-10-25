@echo off
title Troubleshoot Ollama Connection
echo ========================================
echo    Troubleshooting Ollama Connection
echo ========================================
echo.

echo [1/6] Checking if Ollama is installed...
ollama --version > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Ollama is not installed or not in PATH
    echo.
    echo SOLUTION: Install Ollama
    echo 1. Download from: https://ollama.ai/
    echo 2. Install the Windows version
    echo 3. Restart your terminal/command prompt
    echo.
    pause
    exit /b 1
)
echo ✓ Ollama is installed

echo.
echo [2/6] Checking if Ollama server is running...
curl -s http://localhost:11434/api/tags > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Ollama server is not running
    echo.
    echo SOLUTION: Start Ollama server
    echo 1. Run: ollama serve
    echo 2. Or run: start_ollama_cors.bat
    echo 3. Or run: launch_all.bat
    echo.
    echo Starting Ollama server now...
    set OLLAMA_ORIGINS=*
    start "Ollama Server" /MIN ollama serve
    timeout /t 5 /nobreak > nul
    echo ✓ Ollama server started
) else (
    echo ✓ Ollama server is running
)

echo.
echo [3/6] Testing Ollama API endpoints...
echo Testing /api/tags endpoint...
curl -s http://localhost:11434/api/tags
if %errorlevel% neq 0 (
    echo ❌ /api/tags endpoint failed
) else (
    echo ✓ /api/tags endpoint working
)

echo.
echo Testing /api/generate endpoint...
curl -s -X POST http://localhost:11434/api/generate -H "Content-Type: application/json" -d "{\"model\":\"gpt-oss:20b\",\"prompt\":\"Hello\",\"stream\":false}" > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ /api/generate endpoint failed
    echo This might be because the model doesn't exist
) else (
    echo ✓ /api/generate endpoint working
)

echo.
echo [4/6] Checking available models...
echo Available models:
ollama list
if %errorlevel% neq 0 (
    echo ❌ Failed to list models
) else (
    echo ✓ Models listed successfully
)

echo.
echo [5/6] Checking for common issues...
echo.
echo Common Ollama connection issues:
echo.
echo 1. "Connection refused" - Ollama server not running
echo    SOLUTION: Run ollama serve
echo.
echo 2. "Model not found" - Model not pulled
echo    SOLUTION: Run ollama pull gpt-oss:20b
echo.
echo 3. "CORS errors" - CORS not enabled
echo    SOLUTION: Set OLLAMA_ORIGINS=* before starting
echo.
echo 4. "Port 11434 in use" - Another process using the port
echo    SOLUTION: Kill process using port 11434
echo.
echo 5. "Firewall blocking" - Windows Firewall blocking Ollama
echo    SOLUTION: Allow Ollama through Windows Firewall
echo.

echo.
echo [6/6] Testing Python connection...
python -c "import requests; r = requests.get('http://localhost:11434/api/tags'); print('✓ Python can connect to Ollama' if r.status_code == 200 else '❌ Python cannot connect to Ollama')"
if %errorlevel% neq 0 (
    echo ❌ Python connection test failed
) else (
    echo ✓ Python connection test passed
)

echo.
echo ========================================
echo    Ollama Troubleshooting Complete
echo ========================================
echo.
echo If issues persist, try:
echo 1. Restart Ollama: ollama serve
echo 2. Pull the model: ollama pull gpt-oss:20b
echo 3. Check Windows Firewall settings
echo 4. Run: launch_all.bat (starts everything)
echo.
pause
