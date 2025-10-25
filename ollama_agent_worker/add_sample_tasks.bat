@echo off
title Add Sample Tasks
echo ========================================
echo    Adding Sample Tasks
echo ========================================
echo.

REM Create task directories if they don't exist
if not exist "D:\sandbox\sandbox\agent\tasks" (
    echo Creating tasks directory...
    mkdir "D:\sandbox\sandbox\agent\tasks"
)

if not exist "D:\sandbox\sandbox\agent\in_progress" (
    echo Creating in_progress directory...
    mkdir "D:\sandbox\sandbox\agent\in_progress"
)

if not exist "D:\sandbox\sandbox\agent\in_review" (
    echo Creating in_review directory...
    mkdir "D:\sandbox\sandbox\agent\in_review"
)

echo Creating sample task files...

REM Create sample task 1
echo Creating task_001_hello_world.yml...
(
echo title: Hello World Implementation
echo description: |
echo   Create a simple "Hello World" program in Python that prints a greeting message.
echo   The program should be well-documented and include error handling.
echo.
echo acceptance_criteria:
echo   - [ ] Python script created with proper documentation
echo   - [ ] Program prints "Hello World" message
echo   - [ ] Includes basic error handling
echo   - [ ] Code follows Python best practices
echo   - [ ] Comments explain the functionality
echo.
echo priority: low
echo estimated_hours: 2
echo complexity: low
echo.
echo review_checklist:
echo   code_quality:
echo     - [ ] Code is properly formatted
echo     - [ ] Comments are clear and helpful
echo     - [ ] Error handling is appropriate
echo     - [ ] Follows Python conventions
echo.
echo review_guidelines:
echo   minimum_rating: 70
echo   rating_criteria:
echo     90-100: "Excellent - Exceeds all requirements"
echo     80-89:  "Good - Meets all requirements"
echo     70-79:  "Acceptable - Meets basic requirements"
echo     ^<70:   "Needs improvement"
) > "D:\sandbox\sandbox\agent\tasks\task_001_hello_world.yml"

REM Create sample task 2
echo Creating task_002_calculator.yml...
(
echo title: Simple Calculator
echo description: |
echo   Implement a basic calculator that can perform addition, subtraction, multiplication, and division.
echo   Include a user interface and proper input validation.
echo.
echo acceptance_criteria:
echo   - [ ] Calculator supports basic arithmetic operations
echo   - [ ] Input validation for numbers and operations
echo   - [ ] Division by zero handling
echo   - [ ] User-friendly interface
echo   - [ ] Unit tests for all operations
echo.
echo priority: medium
echo estimated_hours: 4
echo complexity: medium
echo.
echo review_checklist:
echo   functionality:
echo     - [ ] All operations work correctly
echo     - [ ] Error handling is robust
echo     - [ ] User interface is intuitive
echo     - [ ] Tests pass successfully
echo.
echo review_guidelines:
echo   minimum_rating: 80
echo   rating_criteria:
echo     90-100: "Excellent - Exceeds all requirements"
echo     80-89:  "Good - Meets all requirements"
echo     70-79:  "Acceptable - Meets basic requirements"
echo     ^<70:   "Needs improvement"
) > "D:\sandbox\sandbox\agent\tasks\task_002_calculator.yml"

REM Create sample task 3
echo Creating task_003_file_manager.yml...
(
echo title: File Manager Utility
echo description: |
echo   Create a command-line file manager that can list, copy, move, and delete files.
echo   Include safety checks and confirmation prompts for destructive operations.
echo.
echo acceptance_criteria:
echo   - [ ] List files in a directory
echo   - [ ] Copy files with progress indication
echo   - [ ] Move files with safety checks
echo   - [ ] Delete files with confirmation
echo   - [ ] Handle file permissions properly
echo   - [ ] Comprehensive error handling
echo.
echo priority: high
echo estimated_hours: 6
echo complexity: high
echo.
echo review_checklist:
echo   security:
echo     - [ ] No unsafe file operations
echo     - [ ] Proper permission checks
echo     - [ ] Confirmation for destructive operations
echo     - [ ] Path traversal protection
echo.
echo review_guidelines:
echo   minimum_rating: 85
echo   rating_criteria:
echo     90-100: "Excellent - Exceeds all requirements"
echo     80-89:  "Good - Meets all requirements"
echo     70-79:  "Acceptable - Meets basic requirements"
echo     ^<70:   "Needs improvement"
) > "D:\sandbox\sandbox\agent\tasks\task_003_file_manager.yml"

echo.
echo ========================================
echo    Sample Tasks Created
echo ========================================
echo.
echo Created 3 sample tasks:
echo - task_001_hello_world.yml (Low complexity)
echo - task_002_calculator.yml (Medium complexity)
echo - task_003_file_manager.yml (High complexity)
echo.
echo Tasks are now available in: D:\sandbox\sandbox\agent\tasks\
echo.
echo Next steps:
echo 1. Start Agent Controller GUI
echo 2. Start Ollama Agent Worker
echo 3. Workers should now find tasks to process
echo.
pause
