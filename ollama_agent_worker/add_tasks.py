#!/usr/bin/env python3
"""
Add sample tasks to the Agent Controller.
This script creates sample tasks that workers can process.
"""

import os
import sys
import requests
from pathlib import Path

def check_agent_controller():
    """Check if Agent Controller is running."""
    try:
        response = requests.get("http://localhost:3000/help", timeout=5)
        if response.status_code == 200:
            print("✓ Agent Controller is running")
            return True
        else:
            print(f"❌ Agent Controller returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Agent Controller is not running")
        print("Please start the Agent Controller first:")
        print("1. Run: start_agent_controller_only.bat")
        print("2. Or run: launch_all.bat")
        return False
    except Exception as e:
        print(f"❌ Error checking Agent Controller: {e}")
        return False

def create_task_directories():
    """Create necessary task directories."""
    base_dir = Path("D:/sandbox/agent_controller_gui_v1")
    
    directories = [
        base_dir / "tasks",
        base_dir / "agent" / "in_progress", 
        base_dir / "agent" / "review_progress"
    ]
    
    for directory in directories:
        directory.mkdir(parents=True, exist_ok=True)
        print(f"✓ Created directory: {directory}")
    
    return base_dir

def create_sample_tasks(base_dir):
    """Create sample tasks."""
    tasks_dir = base_dir / "tasks"
    
    # Task 1: Hello World
    task1 = tasks_dir / "0001_hello_world.yml"
    task1.write_text("""---
title: "Create Hello World Program"
description: "Create a simple hello world program in Python"
requirements:
  - "Create a Python script that prints 'Hello, World!'"
  - "The script should be executable"
  - "Include proper error handling"
criteria:
  - "Script runs without errors"
  - "Outputs 'Hello, World!' exactly"
  - "Code is well-commented"
""")
    print(f"✓ Created task: {task1.name}")
    
    # Task 2: Calculator
    task2 = tasks_dir / "0002_calculator.yml"
    task2.write_text("""---
title: "Create Calculator Program"
description: "Create a simple calculator program"
requirements:
  - "Create a Python script with basic math operations"
  - "Support addition, subtraction, multiplication, division"
  - "Handle division by zero"
criteria:
  - "All operations work correctly"
  - "Division by zero is handled gracefully"
  - "User interface is intuitive"
""")
    print(f"✓ Created task: {task2.name}")
    
    # Task 3: File Manager
    task3 = tasks_dir / "0003_file_manager.yml"
    task3.write_text("""---
title: "Create File Manager Program"
description: "Create a simple file manager program"
requirements:
  - "List files in a directory"
  - "Create new files"
  - "Delete files"
criteria:
  - "All file operations work correctly"
  - "Error handling for invalid paths"
  - "User-friendly interface"
""")
    print(f"✓ Created task: {task3.name}")
    
    return [task1, task2, task3]

def test_agent_controller_endpoints():
    """Test Agent Controller endpoints."""
    try:
        print("\nTesting Agent Controller endpoints...")
        
        # Test help endpoint
        response = requests.get("http://localhost:3000/help", timeout=5)
        if response.status_code == 200:
            print("✓ Help endpoint working")
            print("Available endpoints:")
            print(response.text)
        else:
            print(f"❌ Help endpoint failed: {response.status_code}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error testing endpoints: {e}")
        return False

def main():
    """Main function."""
    print("=" * 60)
    print("    Adding Sample Tasks to Agent Controller")
    print("=" * 60)
    print()
    
    # Check Agent Controller
    print("[1/4] Checking Agent Controller...")
    if not check_agent_controller():
        return False
    
    # Create directories
    print("\n[2/4] Creating task directories...")
    base_dir = create_task_directories()
    
    # Create sample tasks
    print("\n[3/4] Creating sample tasks...")
    tasks = create_sample_tasks(base_dir)
    
    # Test endpoints
    print("\n[4/4] Testing Agent Controller...")
    test_agent_controller_endpoints()
    
    print("\n" + "=" * 60)
    print("✅ Sample tasks added successfully!")
    print("=" * 60)
    print()
    print("Created tasks:")
    for task in tasks:
        print(f"  - {task.name}")
    print()
    print("The workers should now be able to find and process these tasks.")
    print("Check the Ollama Agent Worker logs for task processing.")
    print()
    print("If workers still show 'No tasks available', try:")
    print("1. Restart the Agent Controller")
    print("2. Check if tasks are in the correct directory")
    print("3. Verify the Agent Controller is reading from the tasks directory")
    
    return True

if __name__ == "__main__":
    try:
        success = main()
        if not success:
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n✓ Task creation stopped by user")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)
