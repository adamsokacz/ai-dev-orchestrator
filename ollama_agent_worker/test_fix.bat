@echo off
echo Testing the logger initialization fix...
echo.

python -c "from app.ui.main_window import MainWindow; print('✓ Import successful')"
if %errorlevel% neq 0 (
    echo ❌ Import failed
    pause
    exit /b 1
)

echo ✓ Import test passed
echo.
echo Testing UI creation...
python -c "from app.ui.main_window import MainWindow; from PyQt6.QtWidgets import QApplication; app = QApplication([]); window = MainWindow(); print('✓ UI creation successful'); app.quit()"
if %errorlevel% neq 0 (
    echo ❌ UI creation failed
    pause
    exit /b 1
)

echo ✓ UI creation test passed
echo.
echo ✅ Fix successful! The worker app should now launch without errors.
echo.
echo You can now run: start_worker.bat
pause
