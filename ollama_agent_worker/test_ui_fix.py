#!/usr/bin/env python3
"""
Test the UI initialization fix.
"""

def test_ui_initialization():
    """Test that the MainWindow can be created without errors."""
    try:
        from app.ui.main_window import MainWindow
        from PyQt6.QtWidgets import QApplication
        
        print("Creating QApplication...")
        app = QApplication([])
        
        print("Creating MainWindow...")
        window = MainWindow()
        
        # Check critical components
        checks = [
            ("logger", hasattr(window, 'logger') and window.logger is not None),
            ("log_view", hasattr(window, 'log_view') and window.log_view is not None),
            ("model_combo", hasattr(window, 'model_combo') and window.model_combo is not None),
            ("project_edit", hasattr(window, 'project_edit') and window.project_edit is not None),
        ]
        
        print("\nComponent checks:")
        all_good = True
        for name, check in checks:
            status = "✓" if check else "❌"
            print(f"  {status} {name}")
            if not check:
                all_good = False
        
        if all_good:
            print("\n✅ All components initialized correctly!")
        else:
            print("\n❌ Some components failed to initialize")
        
        app.quit()
        return all_good
        
    except Exception as e:
        print(f"❌ Error during initialization: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("Testing UI initialization fix...")
    if test_ui_initialization():
        print("\n🎉 Fix successful! The worker app should now launch correctly.")
    else:
        print("\n💥 Fix failed. There are still issues to resolve.")
