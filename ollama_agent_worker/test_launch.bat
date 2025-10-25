@echo off
echo Testing the UI initialization fix...
echo.

echo Testing import...
python -c "from app.ui.main_window import MainWindow; print('✓ Import successful')"
if %errorlevel% neq 0 (
    echo ❌ Import failed
    pause
    exit /b 1
)

echo Testing UI creation...
python -c "from app.ui.main_window import MainWindow; from PyQt6.QtWidgets import QApplication; app = QApplication([]); window = MainWindow(); print('✓ UI creation successful'); app.quit()"
if %errorlevel% neq 0 (
    echo ❌ UI creation failed
    pause
    exit /b 1
)

echo.
echo ✅ All tests passed! The worker app should now launch correctly.
echo.
echo You can now run: start_worker.bat
pause
