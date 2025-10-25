@echo off
title Quick Start - Ollama Agent Worker
echo Starting Ollama Agent Worker...

REM Start Ollama in background
set OLLAMA_ORIGINS=*
start "Ollama" /MIN ollama serve

REM Wait a moment
timeout /t 2 /nobreak > nul

REM Start the worker app
python -m app.main
