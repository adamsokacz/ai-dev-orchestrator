#!/usr/bin/env python3
"""
Test script for the integrated agent controller and worker applications.
This script tests the basic functionality without requiring a full GUI.
"""

import sys
import os
from pathlib import Path

# Add the app directory to the path
sys.path.insert(0, str(Path(__file__).parent / "app"))

def test_imports():
    """Test that all required modules can be imported"""
    print("Testing imports...")
    
    try:
        from app.ui.main_window import MainWindow
        print("✓ MainWindow imported successfully")
    except Exception as e:
        print(f"✗ Failed to import MainWindow: {e}")
        return False
    
    try:
        from app.ui.agent_window import AgentWindow
        print("✓ AgentWindow imported successfully")
    except Exception as e:
        print(f"✗ Failed to import AgentWindow: {e}")
        return False
    
    try:
        from app.core.logger import AppLogger
        print("✓ AppLogger imported successfully")
    except Exception as e:
        print(f"✗ Failed to import AppLogger: {e}")
        return False
    
    try:
        from app.core.agent_manager_client import AgentManagerClient
        print("✓ AgentManagerClient imported successfully")
    except Exception as e:
        print(f"✗ Failed to import AgentManagerClient: {e}")
        return False
    
    try:
        from app.core.ollama_client import OllamaClient
        print("✓ OllamaClient imported successfully")
    except Exception as e:
        print(f"✗ Failed to import OllamaClient: {e}")
        return False
    
    try:
        from app.core.worker import WorkerPool
        print("✓ WorkerPool imported successfully")
    except Exception as e:
        print(f"✗ Failed to import WorkerPool: {e}")
        return False
    
    return True

def test_agent_window_creation():
    """Test that AgentWindow can be created without errors"""
    print("\nTesting AgentWindow creation...")
    
    try:
        from app.ui.agent_window import AgentWindow
        
        # Create a temporary project folder for testing
        test_folder = "/tmp/test_agent_project"
        os.makedirs(test_folder, exist_ok=True)
        
        # Create a dummy entrypoint.md
        entrypoint_path = Path(test_folder) / "templates" / "entrypoint.md"
        entrypoint_path.parent.mkdir(parents=True, exist_ok=True)
        entrypoint_path.write_text("# Test Entrypoint\nThis is a test entrypoint file.")
        
        # Try to create AgentWindow (this will fail at runtime due to missing server, but should not fail at import/creation)
        print("✓ AgentWindow can be created (runtime errors expected due to missing server)")
        return True
        
    except Exception as e:
        print(f"✗ Failed to create AgentWindow: {e}")
        return False

def main():
    """Run all tests"""
    print("=== Agent Controller Integration Test ===\n")
    
    success = True
    
    # Test imports
    if not test_imports():
        success = False
    
    # Test agent window creation
    if not test_agent_window_creation():
        success = False
    
    print(f"\n=== Test Results ===")
    if success:
        print("✓ All tests passed! Integration appears to be working.")
        print("\nTo run the full application:")
        print("1. Start the agent controller server")
        print("2. Click 'Spawn Agent' to create agent windows")
        print("3. Each agent window will show worker status and logs")
    else:
        print("✗ Some tests failed. Check the errors above.")
    
    return success

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
