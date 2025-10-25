#!/usr/bin/env python3
"""
Simple verification that the logger initialization fix works.
"""

def test_logger_fix():
    """Test that the MainWindow can be imported without logger errors."""
    try:
        # Test the import
        from app.ui.main_window import MainWindow
        print("✓ MainWindow import successful")
        
        # Test that the class can be instantiated (without showing GUI)
        import sys
        from PyQt6.QtWidgets import QApplication
        
        # Create a minimal app for testing
        app = QApplication([])
        
        # Try to create the window
        window = MainWindow()
        
        # Check if logger exists and is properly initialized
        if hasattr(window, 'logger') and window.logger is not None:
            print("✓ Logger properly initialized")
        else:
            print("❌ Logger not found or not initialized")
            return False
        
        # Check if model combo exists
        if hasattr(window, 'model_combo'):
            print("✓ Model combo exists")
        else:
            print("❌ Model combo not found")
            return False
        
        # Clean up
        app.quit()
        print("✓ MainWindow creation successful")
        return True
        
    except AttributeError as e:
        if "logger" in str(e):
            print(f"❌ Logger initialization error: {e}")
            return False
        else:
            print(f"❌ Other attribute error: {e}")
            return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False

if __name__ == "__main__":
    print("Testing logger initialization fix...")
    if test_logger_fix():
        print("\n✅ Fix successful! The worker app should now launch without errors.")
    else:
        print("\n❌ Fix failed. There may still be issues.")
