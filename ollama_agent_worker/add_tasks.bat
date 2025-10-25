@echo off
title Add Sample Tasks to Agent Controller
echo ========================================
echo    Adding Sample Tasks to Agent Controller
echo ========================================
echo.

echo [1/4] Checking Agent Controller status...
curl -s http://localhost:3000/help > nul 2>&1
if %errorlevel% neq 0 (
    echo ❌ Agent Controller is not running
    echo Please start the Agent Controller first:
    echo 1. Run: start_agent_controller_only.bat
    echo 2. Or run: launch_all.bat
    pause
    exit /b 1
)
echo ✓ Agent Controller is running

echo.
echo [2/4] Creating task directories...
if not exist "D:\sandbox\agent_controller_gui_v1\tasks" mkdir "D:\sandbox\agent_controller_gui_v1\tasks"
if not exist "D:\sandbox\agent_controller_gui_v1\agent\in_progress" mkdir "D:\sandbox\agent_controller_gui_v1\agent\in_progress"
if not exist "D:\sandbox\agent_controller_gui_v1\agent\review_progress" mkdir "D:\sandbox\agent_controller_gui_v1\agent\review_progress"
echo ✓ Task directories created

echo.
echo [3/4] Creating sample tasks...
echo Creating task 1: Hello World Program
echo --- > "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo title: "Create Hello World Program" >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo description: "Create a simple hello world program in Python" >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo requirements: >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo   - "Create a Python script that prints 'Hello, World!'" >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo   - "The script should be executable" >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo   - "Include proper error handling" >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo criteria: >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo   - "Script runs without errors" >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo   - "Outputs 'Hello, World!' exactly" >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"
echo   - "Code is well-commented" >> "D:\sandbox\agent_controller_gui_v1\tasks\0001_hello_world.yml"

echo Creating task 2: Calculator Program
echo --- > "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo title: "Create Calculator Program" >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo description: "Create a simple calculator program" >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo requirements: >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo   - "Create a Python script with basic math operations" >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo   - "Support addition, subtraction, multiplication, division" >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo   - "Handle division by zero" >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo criteria: >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo   - "All operations work correctly" >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo   - "Division by zero is handled gracefully" >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"
echo   - "User interface is intuitive" >> "D:\sandbox\agent_controller_gui_v1\tasks\0002_calculator.yml"

echo Creating task 3: File Manager
echo --- > "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo title: "Create File Manager Program" >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo description: "Create a simple file manager program" >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo requirements: >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo   - "List files in a directory" >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo   - "Create new files" >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo   - "Delete files" >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo criteria: >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo   - "All file operations work correctly" >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo   - "Error handling for invalid paths" >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"
echo   - "User-friendly interface" >> "D:\sandbox\agent_controller_gui_v1\tasks\0003_file_manager.yml"

echo ✓ Sample tasks created

echo.
echo [4/4] Testing Agent Controller endpoints...
curl -s http://localhost:3000/help
echo.
echo.
echo ✅ Sample tasks added successfully!
echo.
echo The workers should now be able to find and process these tasks.
echo Check the Ollama Agent Worker logs for task processing.
echo.
pause
