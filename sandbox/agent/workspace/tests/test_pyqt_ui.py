"""Tests for PyQt UI component."""

import json
import os
import shutil
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.pyqt_ui import MainWindow, WorkerThread, create_application  # noqa: E402
from project.logging_util import read_logs  # noqa: E402


class TestPyQtUI(TestCase):
    """Test cases for PyQt UI functionality."""
    
    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir) if self.tmp_dir.exists() else None)
    
    def test_worker_thread_setup_operation(self):
        """Test worker thread setup operation."""
        target_path = self.tmp_dir / "test_install"
        thread = WorkerThread("setup", target_path)
        
        # Mock the bridge to avoid actual file operations
        with mock.patch.object(thread.bridge, 'trigger_setup') as mock_setup:
            thread.run()
            mock_setup.assert_called_once_with(target_path)
    
    def test_worker_thread_status_operation(self):
        """Test worker thread status operation."""
        target_path = self.tmp_dir / "test_install"
        thread = WorkerThread("status", target_path)
        
        with mock.patch.object(thread.bridge, 'trigger_status') as mock_status:
            thread.run()
            mock_status.assert_called_once_with(target_path)
    
    def test_worker_thread_dependencies_operation(self):
        """Test worker thread dependencies operation."""
        output_path = self.tmp_dir / "deps.json"
        thread = WorkerThread("dependencies", output_path=output_path)
        
        with mock.patch.object(thread.bridge, 'trigger_dependency_scan') as mock_deps:
            thread.run()
            mock_deps.assert_called_once_with(output_path)
    
    def test_worker_thread_error_handling(self):
        """Test worker thread error handling."""
        thread = WorkerThread("setup", Path("/nonexistent/path"))
        
        # Mock the bridge to raise an exception
        with mock.patch.object(thread.bridge, 'trigger_setup', side_effect=Exception("Test error")):
            thread.run()
            # The error should be caught and not crash the thread
    
    def test_main_window_initialization(self):
        """Test main window initialization."""
        # Create a mock QApplication to avoid GUI initialization issues
        with mock.patch('project.pyqt_ui.QApplication'):
            window = MainWindow()
            self.assertIsNotNone(window.target_input)
            self.assertIsNotNone(window.setup_button)
            self.assertIsNotNone(window.status_button)
            self.assertIsNotNone(window.deps_button)
    
    def test_get_target_path(self):
        """Test getting target path from input."""
        with mock.patch('project.pyqt_ui.QApplication'):
            window = MainWindow()
            window.target_input.setText("/test/path")
            result = window.get_target_path()
            self.assertEqual(result, Path("/test/path"))
    
    def test_add_status_message(self):
        """Test adding status messages."""
        with mock.patch('project.pyqt_ui.QApplication'):
            window = MainWindow()
            initial_count = window.status_output.toPlainText().count('\n')
            window.add_status_message("Test message")
            final_count = window.status_output.toPlainText().count('\n')
            self.assertGreater(final_count, initial_count)
    
    def test_browse_directory(self):
        """Test directory browsing functionality."""
        with mock.patch('project.pyqt_ui.QApplication'), \
             mock.patch('project.pyqt_ui.QFileDialog') as mock_dialog:
            
            mock_dialog.getExistingDirectory.return_value = "/test/directory"
            window = MainWindow()
            window.browse_directory()
            self.assertEqual(window.target_input.text(), "/test/directory")
    
    def test_trigger_setup_without_target(self):
        """Test setup trigger without target directory."""
        with mock.patch('project.pyqt_ui.QApplication'), \
             mock.patch('project.pyqt_ui.QMessageBox') as mock_msg:
            
            window = MainWindow()
            window.target_input.setText("")
            window.trigger_setup()
            mock_msg.warning.assert_called_once()
    
    def test_trigger_status_without_target(self):
        """Test status trigger without target directory."""
        with mock.patch('project.pyqt_ui.QApplication'), \
             mock.patch('project.pyqt_ui.QMessageBox') as mock_msg:
            
            window = MainWindow()
            window.target_input.setText("")
            window.trigger_status()
            mock_msg.warning.assert_called_once()
    
    def test_start_operation_already_running(self):
        """Test starting operation when one is already running."""
        with mock.patch('project.pyqt_ui.QApplication'), \
             mock.patch('project.pyqt_ui.QMessageBox') as mock_msg:
            
            window = MainWindow()
            window.target_input.setText(str(self.tmp_dir))
            
            # Mock a running thread
            mock_thread = mock.MagicMock()
            mock_thread.isRunning.return_value = True
            window.worker_thread = mock_thread
            
            window.trigger_setup()
            mock_msg.information.assert_called_once()
    
    def test_handle_error(self):
        """Test error handling."""
        with mock.patch('project.pyqt_ui.QApplication'), \
             mock.patch('project.pyqt_ui.QMessageBox') as mock_msg:
            
            window = MainWindow()
            window.handle_error("Test error message")
            mock_msg.critical.assert_called_once()
    
    def test_handle_operation_completed(self):
        """Test operation completion handling."""
        with mock.patch('project.pyqt_ui.QApplication'):
            window = MainWindow()
            window.handle_operation_completed("Test completion message")
            # Should not raise any exceptions
    
    def test_application_creation(self):
        """Test application creation."""
        with mock.patch('project.pyqt_ui.QApplication') as mock_app:
            app = create_application()
            mock_app.assert_called_once()
    
    def test_ui_logging_integration(self):
        """Test that UI operations are properly logged."""
        with mock.patch('project.pyqt_ui.QApplication'):
            window = MainWindow()
            
            # Check that initialization is logged
            logs = read_logs()
            ui_logs = [log for log in logs if log.get("event") == "ui_initialized"]
            self.assertTrue(len(ui_logs) > 0)
    
    def test_environment_variable_initial_target(self):
        """Test that initial target is set from environment variable."""
        with mock.patch('project.pyqt_ui.QApplication'):
            # Set environment variable
            os.environ["INITIAL_TARGET"] = "/custom/path"
            
            try:
                window = MainWindow()
                self.assertEqual(window.target_input.text(), "/custom/path")
            finally:
                # Clean up environment
                if "INITIAL_TARGET" in os.environ:
                    del os.environ["INITIAL_TARGET"]
    
    def test_ui_performance_requirements(self):
        """Test that UI meets performance requirements."""
        import time
        
        with mock.patch('project.pyqt_ui.QApplication'):
            start_time = time.time()
            window = MainWindow()
            end_time = time.time()
            
            # UI should initialize quickly (under 1.5s as per requirements)
            initialization_time = end_time - start_time
            self.assertLess(initialization_time, 1.5, 
                           f"UI initialization took {initialization_time:.2f}s, should be under 1.5s")
    
    def test_no_blocking_operations(self):
        """Test that UI operations are non-blocking."""
        with mock.patch('project.pyqt_ui.QApplication'):
            window = MainWindow()
            
            # All operations should use worker threads
            self.assertIsNone(window.worker_thread)
            
            # Starting an operation should create a worker thread
            window.target_input.setText(str(self.tmp_dir))
            window.start_operation("setup", Path(self.tmp_dir))
            
            # Should have created a worker thread
            self.assertIsNotNone(window.worker_thread)
            self.assertIsInstance(window.worker_thread, WorkerThread)
