# Ollama Agent Worker - Troubleshooting Guide

## Common Issues and Solutions

### 1. "No module named 'yaml'" Error
**Problem**: PyYAML is not installed
**Solution**: 
```bash
pip install PyYAML==6.0.1
```

### 2. "Ollama server is not running" Error
**Problem**: Ollama service is not started
**Solution**:
```bash
# Start Ollama server
ollama serve

# Or run the setup script
setup_ollama.bat
```

### 3. "500 Server Error" from Ollama
**Problem**: Model doesn't exist or Ollama is misconfigured
**Solution**:
```bash
# Check available models
ollama list

# Pull a model if none exist
ollama pull gpt-oss:20b

# Or try a different model
ollama pull llama3.2
```

### 4. "Agent Manager connect failed: 405 Client Error"
**Problem**: Agent Manager is not running or using wrong HTTP method
**Solution**: This is expected if the Agent Manager is not running. The application will work for local Ollama operations.

### 5. "entrypoint.md not found" Error
**Problem**: No entrypoint.md file in the selected directory
**Solution**: 
- Select a directory that contains an `entrypoint.md` file
- The application will search recursively for this file

### 6. JSON Parsing Errors
**Problem**: Corrupted task status files
**Solution**: Delete the `task_status.json` file to reset:
```bash
del task_status.json
```

### 7. Memory Issues
**Problem**: High memory usage with large projects
**Solution**: 
- Reduce the number of worker threads
- Close other applications
- Consider using a smaller model

## Setup Checklist

1. ✅ Install Python 3.10+
2. ✅ Install dependencies: `pip install -r requirements.txt`
3. ✅ Install Ollama from https://ollama.ai/
4. ✅ Start Ollama server: `ollama serve`
5. ✅ Pull a model: `ollama pull gpt-oss:20b`
6. ✅ Start Agent Manager (optional)
7. ✅ Run application: `python -m app.main`

## Performance Tips

- Use fewer worker threads for large projects
- Ensure Ollama has enough RAM allocated
- Close unnecessary applications
- Use SSD storage for better performance

## Getting Help

If you encounter issues not covered here:
1. Check the application logs in the GUI
2. Look for error files in the `error_logs` directory
3. Check the `task_status.json` file for task states
4. Verify Ollama is running: `curl http://localhost:11434/api/tags`
