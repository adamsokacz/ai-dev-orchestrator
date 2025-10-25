#!/usr/bin/env python3
"""
Ollama Agent Worker Launcher
Simple Python script to launch the Ollama Agent Worker application.
"""

import subprocess
import sys
import time
import os
from pathlib import Path

def check_ollama():
    """Check if Ollama is installed and running."""
    try:
        result = subprocess.run(['ollama', '--version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print("✓ Ollama is installed")
            return True
        else:
            print("❌ Ollama is not properly installed")
            return False
    except (subprocess.TimeoutExpired, FileNotFoundError):
        print("❌ Ollama is not installed or not in PATH")
        print("Please install Ollama from https://ollama.ai/")
        return False
    except Exception as e:
        print(f"❌ Error checking Ollama: {e}")
        return False

def start_ollama_server():
    """Start Ollama server with CORS enabled."""
    try:
        print("Starting Ollama server with CORS...")
        os.environ['OLLAMA_ORIGINS'] = '*'
        
        # Start Ollama server in background
        subprocess.Popen(['ollama', 'serve'], 
                        stdout=subprocess.DEVNULL, 
                        stderr=subprocess.DEVNULL)
        
        # Wait for server to start
        time.sleep(3)
        print("✓ Ollama server started")
        return True
    except Exception as e:
        print(f"❌ Failed to start Ollama server: {e}")
        return False

def start_worker_app():
    """Start the Ollama Agent Worker application."""
    try:
        print("Starting Ollama Agent Worker GUI...")
        subprocess.run([sys.executable, '-m', 'app.main'])
        return True
    except KeyboardInterrupt:
        print("\n✓ Ollama Agent Worker stopped by user")
        return True
    except Exception as e:
        print(f"❌ Failed to start Ollama Agent Worker: {e}")
        return False

def main():
    """Main launcher function."""
    print("=" * 50)
    print("    Ollama Agent Worker Launcher")
    print("=" * 50)
    print()
    
    # Check if we're in the right directory
    if not Path("app/main.py").exists():
        print("❌ Please run this script from the ollama_agent_worker directory")
        print("Current directory:", os.getcwd())
        return False
    
    # Check Ollama installation
    if not check_ollama():
        return False
    
    # Start Ollama server
    if not start_ollama_server():
        return False
    
    print()
    print("=" * 50)
    print("    Ollama Agent Worker Started")
    print("=" * 50)
    print()
    print("Instructions:")
    print("1. Select your project folder")
    print("2. Choose a model from the dropdown")
    print("3. Click 'Test Model' to verify")
    print("4. Click 'Start' to begin work")
    print()
    
    # Start the worker app
    return start_worker_app()

if __name__ == "__main__":
    try:
        success = main()
        if not success:
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n✓ Launcher stopped by user")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)
