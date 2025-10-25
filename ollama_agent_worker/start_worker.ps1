# Ollama Agent Worker Launcher - PowerShell Version
# Run with: powershell -ExecutionPolicy Bypass -File start_worker.ps1

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "    Ollama Agent Worker Launcher" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Check if we're in the right directory
if (-not (Test-Path "app\main.py")) {
    Write-Host "❌ Please run this script from the ollama_agent_worker directory" -ForegroundColor Red
    Write-Host "Current directory: $(Get-Location)" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# Check Ollama installation
Write-Host "[1/3] Checking Ollama installation..." -ForegroundColor Yellow
try {
    $ollamaVersion = ollama --version 2>$null
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✓ Ollama is installed" -ForegroundColor Green
    } else {
        throw "Ollama not found"
    }
} catch {
    Write-Host "❌ Ollama is not installed or not in PATH" -ForegroundColor Red
    Write-Host "Please install Ollama from https://ollama.ai/" -ForegroundColor Yellow
    Read-Host "Press Enter to exit"
    exit 1
}

# Start Ollama server
Write-Host ""
Write-Host "[2/3] Starting Ollama server with CORS..." -ForegroundColor Yellow
$env:OLLAMA_ORIGINS = "*"
Start-Process -FilePath "ollama" -ArgumentList "serve" -WindowStyle Minimized -PassThru | Out-Null
Start-Sleep -Seconds 3
Write-Host "✓ Ollama server started" -ForegroundColor Green

# Start the worker app
Write-Host ""
Write-Host "[3/3] Starting Ollama Agent Worker GUI..." -ForegroundColor Yellow
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "    Ollama Agent Worker Started" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Instructions:" -ForegroundColor White
Write-Host "1. Select your project folder" -ForegroundColor Gray
Write-Host "2. Choose a model from the dropdown" -ForegroundColor Gray
Write-Host "3. Click 'Test Model' to verify" -ForegroundColor Gray
Write-Host "4. Click 'Start' to begin work" -ForegroundColor Gray
Write-Host ""

try {
    python -m app.main
} catch {
    Write-Host "❌ Failed to start Ollama Agent Worker" -ForegroundColor Red
    Write-Host "Error: $_" -ForegroundColor Red
    Read-Host "Press Enter to exit"
    exit 1
}

Write-Host ""
Write-Host "✓ Ollama Agent Worker has been launched" -ForegroundColor Green
Read-Host "Press Enter to exit"
