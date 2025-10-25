@echo off
echo Starting Ollama server with CORS enabled...
set OLLAMA_ORIGINS=*
ollama serve
