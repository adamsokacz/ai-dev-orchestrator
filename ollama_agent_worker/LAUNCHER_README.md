# Ollama Agent Worker Launchers

This directory contains several scripts to launch the Ollama Agent Worker application.

## 🚀 Quick Start

### **Windows Batch Files:**

1. **`start_worker.bat`** - Simple launcher
   - Starts Ollama server with CORS
   - Launches the worker GUI
   - Good for daily use

2. **`start_worker_advanced.bat`** - Advanced launcher
   - Checks Python and Ollama installation
   - Provides detailed status messages
   - Good for troubleshooting

3. **`start_worker_quick.bat`** - Minimal launcher
   - Fastest startup
   - Minimal output
   - Good for testing

### **Python Scripts:**

4. **`start_worker.py`** - Python launcher
   - Cross-platform Python script
   - Detailed error checking
   - Good for development

### **PowerShell Script:**

5. **`start_worker.ps1`** - PowerShell launcher
   - Windows PowerShell version
   - Colored output
   - Good for Windows users

## 📋 Usage

### **Recommended (Windows):**
```bash
start_worker.bat
```

### **For Troubleshooting:**
```bash
start_worker_advanced.bat
```

### **For Development:**
```bash
python start_worker.py
```

### **PowerShell Users:**
```powershell
powershell -ExecutionPolicy Bypass -File start_worker.ps1
```

## 🔧 What Each Script Does

1. **Checks Dependencies** (advanced versions only)
   - Python installation
   - Ollama installation

2. **Starts Ollama Server**
   - Sets `OLLAMA_ORIGINS=*` for CORS
   - Runs in background

3. **Launches Worker GUI**
   - Runs `python -m app.main`
   - Opens the PyQt6 interface

## 🎯 Features

- **Model Selection**: Choose from available Ollama models
- **Project Folder**: Select your project directory
- **Model Testing**: Test models before starting work
- **Config Persistence**: Remembers your settings

## 🚨 Troubleshooting

If a script fails:

1. **Check Ollama**: Run `ollama --version`
2. **Check Python**: Run `python --version`
3. **Check Dependencies**: Run `pip install -r requirements.txt`
4. **Use Advanced Script**: Try `start_worker_advanced.bat`

## 📁 File Structure

```
ollama_agent_worker/
├── start_worker.bat          # Simple launcher
├── start_worker_advanced.bat # Advanced launcher
├── start_worker_quick.bat   # Quick launcher
├── start_worker.py          # Python launcher
├── start_worker.ps1         # PowerShell launcher
└── LAUNCHER_README.md       # This file
```

## 🎉 Success!

Once launched, you'll see the Ollama Agent Worker GUI where you can:
- Select your project folder
- Choose an Ollama model
- Test the model
- Start processing tasks
