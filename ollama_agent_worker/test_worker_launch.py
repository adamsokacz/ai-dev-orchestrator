#!/usr/bin/env python3
"""
Test script to verify the Ollama Agent Worker launches without errors.
"""

import sys
import subprocess
import time
from pathlib import Path

def test_import():
    """Test if the main module can be imported without errors."""
    try:
        from app.ui.main_window import MainWindow
        from PyQt6.QtWidgets import QApplication
        print("✓ Imports successful")
        return True
    except Exception as e:
        print(f"❌ Import error: {e}")
        return False

def test_ui_creation():
    """Test if the UI can be created without errors."""
    try:
        from app.ui.main_window import MainWindow
        from PyQt6.QtWidgets import QApplication
        
        app = QApplication([])
        window = MainWindow()
        
        # Check if logger is properly initialized
        if hasattr(window, 'logger') and window.logger is not None:
            print("✓ Logger initialized correctly")
        else:
            print("❌ Logger not initialized")
            return False
        
        # Check if model combo is populated
        if window.model_combo.count() > 0:
            print(f"✓ Model dropdown populated with {window.model_combo.count()} models")
        else:
            print("⚠️  No models found in dropdown (this is normal if Ollama is not running)")
        
        app.quit()
        print("✓ UI creation successful")
        return True
        
    except Exception as e:
        print(f"❌ UI creation error: {e}")
        return False

def main():
    """Run all tests."""
    print("=" * 50)
    print("    Testing Ollama Agent Worker Launch")
    print("=" * 50)
    print()
    
    # Test 1: Import test
    print("[1/2] Testing imports...")
    if not test_import():
        return False
    
    # Test 2: UI creation test
    print("\n[2/2] Testing UI creation...")
    if not test_ui_creation():
        return False
    
    print("\n" + "=" * 50)
    print("✅ All tests passed! Worker app should launch correctly.")
    print("=" * 50)
    return True

if __name__ == "__main__":
    success = main()
    if not success:
        print("\n❌ Tests failed. Please check the errors above.")
        sys.exit(1)
    else:
        print("\n🎉 Ready to launch! Run: start_worker.bat")
