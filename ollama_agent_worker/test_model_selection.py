#!/usr/bin/env python3
"""
Test script to verify Ollama model selection functionality.
This script tests the model loading and selection features.
"""

import subprocess
import sys
from pathlib import Path

def test_ollama_list():
    """Test if ollama list command works."""
    try:
        result = subprocess.run(['ollama', 'list'], capture_output=True, text=True, timeout=10)
        if result.returncode == 0:
            print("✓ Ollama list command successful")
            print("Available models:")
            for line in result.stdout.strip().split('\n')[1:]:  # Skip header
                if line.strip():
                    model_name = line.split()[0]
                    print(f"  - {model_name}")
            return True
        else:
            print(f"✗ Ollama list failed: {result.stderr}")
            return False
    except subprocess.TimeoutExpired:
        print("✗ Ollama list timed out")
        return False
    except FileNotFoundError:
        print("✗ Ollama not found in PATH")
        return False
    except Exception as e:
        print(f"✗ Error running ollama list: {e}")
        return False

def test_ollama_serve():
    """Test if Ollama server is running."""
    try:
        import requests
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            print("✓ Ollama server is running")
            return True
        else:
            print(f"✗ Ollama server returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("✗ Ollama server is not running")
        print("  Start it with: ollama serve")
        return False
    except Exception as e:
        print(f"✗ Error checking Ollama server: {e}")
        return False

def main():
    print("=" * 50)
    print("Ollama Model Selection Test")
    print("=" * 50)
    
    print("\n1. Testing Ollama installation...")
    if not test_ollama_list():
        print("\n❌ Ollama is not properly installed or configured")
        print("Please install Ollama from https://ollama.ai/")
        return False
    
    print("\n2. Testing Ollama server...")
    if not test_ollama_serve():
        print("\n❌ Ollama server is not running")
        print("Please start it with: ollama serve")
        return False
    
    print("\n3. Testing model selection UI...")
    try:
        # Test the model loading functionality
        from app.ui.main_window import MainWindow
        from PyQt6.QtWidgets import QApplication
        
        app = QApplication([])
        window = MainWindow()
        
        # Check if models were loaded
        model_count = window.model_combo.count()
        if model_count > 0:
            print(f"✓ Loaded {model_count} models in dropdown")
            print("Available models in UI:")
            for i in range(model_count):
                print(f"  - {window.model_combo.itemText(i)}")
        else:
            print("✗ No models loaded in dropdown")
            return False
        
        app.quit()
        return True
        
    except Exception as e:
        print(f"✗ Error testing UI: {e}")
        return False

if __name__ == "__main__":
    success = main()
    if success:
        print("\n✅ All tests passed! Model selection should work correctly.")
    else:
        print("\n❌ Some tests failed. Please check the issues above.")
        sys.exit(1)
