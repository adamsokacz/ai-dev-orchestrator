"""PyQt UI component for the program setup toolkit."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from .logging_util import log_event
from .pyqt_bridge import PyQtActionBridge

try:  # pragma: no cover - optional dependency
    from PyQt5.QtCore import QThread, pyqtSignal, QTimer
    from PyQt5.QtWidgets import (
        QApplication,
        QMainWindow,
        QWidget,
        QVBoxLayout,
        QHBoxLayout,
        QPushButton,
        QLabel,
        QLineEdit,
        QTextEdit,
        QFileDialog,
        QMessageBox,
        QProgressBar,
        QGroupBox,
        QGridLayout,
    )
except ImportError:  # pragma: no cover - fallback when PyQt not available
    # Create dummy classes for testing without PyQt
    class QApplication:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._args = args
            self._kwargs = kwargs
        
        def exec_(self):  # type: ignore[misc]
            return 0

    class QMainWindow:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._central_widget = None
        
        def setWindowTitle(self, title):  # type: ignore[misc]
            pass
        
        def setGeometry(self, x, y, w, h):  # type: ignore[misc]
            pass
        
        def setCentralWidget(self, widget):  # type: ignore[misc]
            self._central_widget = widget
        
        def show(self):  # type: ignore[misc]
            pass

    class QWidget:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            pass

    class QVBoxLayout:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self.items = []
        
        def addWidget(self, widget):  # type: ignore[misc]
            self.items.append(widget)
        
        def addLayout(self, layout):  # type: ignore[misc]
            self.items.append(layout)

    class QHBoxLayout:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self.items = []
        
        def addWidget(self, widget):  # type: ignore[misc]
            self.items.append(widget)
        
        def addStretch(self):  # type: ignore[misc]
            self.items.append("stretch")

    class MockSignal:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._subscribers = []
        
        def emit(self, *args, **kwargs):  # type: ignore[misc]
            for callback in self._subscribers:
                callback(*args, **kwargs)
        
        def connect(self, func):  # type: ignore[misc]
            self._subscribers.append(func)

    class QPushButton:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._clicked_signal = MockSignal()
            self._checkable = False
            self._tooltip = ""
        
        @property
        def clicked(self):  # type: ignore[misc]
            return self._clicked_signal
        
        def setCheckable(self, checkable):  # type: ignore[misc]
            self._checkable = checkable
        
        def setToolTip(self, tip):  # type: ignore[misc]
            self._tooltip = tip

    class QLabel:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            pass

    class QLineEdit:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._text = ""
            self._placeholder = ""
        
        def setPlaceholderText(self, text):  # type: ignore[misc]
            self._placeholder = text
        
        def setText(self, text):  # type: ignore[misc]
            self._text = text
        
        def text(self):  # type: ignore[misc]
            return self._text

    class QTextEdit:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._readonly = False
            self._max_height = None
            self._lines = []
        
        def setReadOnly(self, readonly):  # type: ignore[misc]
            self._readonly = readonly
        
        def setMaximumHeight(self, height):  # type: ignore[misc]
            self._max_height = height
        
        def append(self, text):  # type: ignore[misc]
            self._lines.append(text)
        
        def ensureCursorVisible(self):  # type: ignore[misc]
            pass
        
        def toPlainText(self):  # type: ignore[misc]
            return "\n".join(self._lines)

    class QFileDialog:  # type: ignore[misc]
        @staticmethod
        def getExistingDirectory(*args, **kwargs):  # type: ignore[misc]
            return ""

    class QMessageBox:  # type: ignore[misc]
        @staticmethod
        def information(*args, **kwargs):  # type: ignore[misc]
            pass
        
        @staticmethod
        def warning(*args, **kwargs):  # type: ignore[misc]
            pass
        
        @staticmethod
        def critical(*args, **kwargs):  # type: ignore[misc]
            pass

    class QProgressBar:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._visible = False
            self._range = (0, 100)
        
        def setVisible(self, visible):  # type: ignore[misc]
            self._visible = visible
        
        def setRange(self, min_val, max_val):  # type: ignore[misc]
            self._range = (min_val, max_val)

    class QGroupBox:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._title = args[0] if args else ""

    class QGridLayout:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._items = {}
        
        def addWidget(self, widget, row, col):  # type: ignore[misc]
            self._items[(row, col)] = widget

    class QThread:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            self._running = False
        
        def start(self):  # type: ignore[misc]
            self._running = True
            self.run()
            self._running = False
        
        def isRunning(self):  # type: ignore[misc]
            return self._running
        
        def run(self):  # type: ignore[misc]
            pass

    def pyqtSignal(*args, **kwargs):  # type: ignore[misc]
        return MockSignal()

    class QTimer:  # type: ignore[misc]
        def __init__(self, *args, **kwargs):  # type: ignore[misc]
            pass

        def start(self, *args, **kwargs):  # type: ignore[misc]
            pass

        def stop(self):  # type: ignore[misc]
            pass


class WorkerThread(QThread):
    """Worker thread for non-blocking operations."""
    
    status_updated = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    operation_completed = pyqtSignal(str)
    
    def __init__(self, operation: str, target_path: Optional[Path] = None, output_path: Optional[Path] = None):
        super().__init__()
        self.operation = operation
        self.target_path = target_path
        self.output_path = output_path
        self.bridge = PyQtActionBridge(
            on_status=self.status_updated.emit,
            on_error=self.error_occurred.emit
        )
    
    def run(self):
        """Execute the operation in the background thread."""
        try:
            if self.operation == "setup":
                if self.target_path:
                    self.bridge.trigger_setup(self.target_path)
                    self.operation_completed.emit("Setup completed successfully.")
            elif self.operation == "status":
                if self.target_path:
                    self.bridge.trigger_status(self.target_path)
            elif self.operation == "dependencies":
                self.bridge.trigger_dependency_scan(self.output_path)
                self.operation_completed.emit("Dependency scan completed.")
        except Exception as exc:
            self.error_occurred.emit(f"Operation failed: {str(exc)}")


class MainWindow(QMainWindow):
    """Main PyQt application window."""
    
    def __init__(self):
        super().__init__()
        self.worker_thread: Optional[WorkerThread] = None
        self.init_ui()
        log_event("ui_initialized", {"component": "MainWindow"})
    
    def init_ui(self):
        """Initialize the user interface."""
        self.setWindowTitle("Program Setup Toolkit")
        self.setGeometry(100, 100, 800, 600)
        
        # Central widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        
        # Main layout
        main_layout = QVBoxLayout(central_widget)
        
        # Target directory selection
        dir_group = QGroupBox("Target Directory")
        dir_layout = QGridLayout(dir_group)
        
        self.target_input = QLineEdit()
        self.target_input.setPlaceholderText("Select target directory for installation...")
        
        # Set initial target from environment or default
        import os
        initial_target = os.environ.get("INITIAL_TARGET", str(Path.home() / "MyApp"))
        self.target_input.setText(initial_target)
        
        browse_button = QPushButton("Browse...")
        browse_button.clicked.connect(self.browse_directory)
        
        dir_layout.addWidget(QLabel("Target:"), 0, 0)
        dir_layout.addWidget(self.target_input, 0, 1)
        dir_layout.addWidget(browse_button, 0, 2)
        
        main_layout.addWidget(dir_group)
        
        # Action buttons
        actions_group = QGroupBox("Actions")
        actions_layout = QVBoxLayout(actions_group)
        
        # Setup section
        setup_layout = QHBoxLayout()
        self.setup_button = QPushButton("Initialize Setup")
        self.setup_button.clicked.connect(self.trigger_setup)
        self.force_checkbox = QPushButton("Force Overwrite")
        self.force_checkbox.setCheckable(True)
        self.force_checkbox.setToolTip("Overwrite existing installation")
        setup_layout.addWidget(self.setup_button)
        setup_layout.addWidget(self.force_checkbox)
        setup_layout.addStretch()
        actions_layout.addLayout(setup_layout)
        
        # Status section
        status_layout = QHBoxLayout()
        self.status_button = QPushButton("Check Status")
        self.status_button.clicked.connect(self.trigger_status)
        status_layout.addWidget(self.status_button)
        status_layout.addStretch()
        actions_layout.addLayout(status_layout)
        
        # Dependencies section
        deps_layout = QHBoxLayout()
        self.deps_button = QPushButton("Scan Dependencies")
        self.deps_button.clicked.connect(self.trigger_dependency_scan)
        deps_layout.addWidget(self.deps_button)
        deps_layout.addStretch()
        actions_layout.addLayout(deps_layout)
        
        main_layout.addWidget(actions_group)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        main_layout.addWidget(self.progress_bar)
        
        # Status output
        output_group = QGroupBox("Status Output")
        output_layout = QVBoxLayout(output_group)
        
        self.status_output = QTextEdit()
        self.status_output.setReadOnly(True)
        self.status_output.setMaximumHeight(200)
        output_layout.addWidget(self.status_output)
        
        main_layout.addWidget(output_group)
        
        # Initial status message
        self.add_status_message("Program Setup Toolkit ready.")
    
    def browse_directory(self):
        """Open directory browser dialog."""
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select Target Directory",
            str(Path.home())
        )
        if directory:
            self.target_input.setText(directory)
    
    def get_target_path(self) -> Path:
        """Get the current target path from input."""
        return Path(self.target_input.text().strip())
    
    def add_status_message(self, message: str):
        """Add a message to the status output."""
        self.status_output.append(f"[{self.get_timestamp()}] {message}")
        self.status_output.ensureCursorVisible()
    
    def get_timestamp(self) -> str:
        """Get current timestamp for logging."""
        from datetime import datetime
        return datetime.now().strftime("%H:%M:%S")
    
    def trigger_setup(self):
        """Trigger program setup in background thread."""
        raw = self.target_input.text().strip()
        if not raw:
            QMessageBox.warning(self, "Warning", "Please select a target directory.")
            return
        target_path = Path(raw)
        
        self.start_operation("setup", target_path)
    
    def trigger_status(self):
        """Trigger status check in background thread."""
        raw = self.target_input.text().strip()
        if not raw:
            QMessageBox.warning(self, "Warning", "Please select a target directory.")
            return
        target_path = Path(raw)
        
        self.start_operation("status", target_path)
    
    def trigger_dependency_scan(self):
        """Trigger dependency scan in background thread."""
        output_path = Path("run_artifacts/reports/dependency_report.json")
        self.start_operation("dependencies", output_path=output_path)
    
    def start_operation(self, operation: str, target_path: Optional[Path] = None, output_path: Optional[Path] = None):
        """Start an operation in a background thread."""
        if self.worker_thread and self.worker_thread.isRunning():
            QMessageBox.information(self, "Info", "An operation is already in progress.")
            return
        
        self.worker_thread = WorkerThread(operation, target_path, output_path)
        self.worker_thread.status_updated.connect(self.add_status_message)
        self.worker_thread.error_occurred.connect(self.handle_error)
        self.worker_thread.operation_completed.connect(self.handle_operation_completed)
        
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)  # Indeterminate progress
        self.worker_thread.start()
        
        log_event("operation_started", {"operation": operation, "target": str(target_path) if target_path else None})
    
    def handle_error(self, error_message: str):
        """Handle errors from worker thread."""
        self.add_status_message(f"ERROR: {error_message}")
        self.progress_bar.setVisible(False)
        QMessageBox.critical(self, "Error", error_message)
        log_event("operation_error", {"error": error_message})
    
    def handle_operation_completed(self, message: str):
        """Handle successful operation completion."""
        self.add_status_message(f"SUCCESS: {message}")
        self.progress_bar.setVisible(False)
        log_event("operation_completed", {"message": message})


def create_application() -> QApplication:
    """Create and configure the QApplication."""
    app = QApplication(sys.argv)
    app.setApplicationName("Program Setup Toolkit")
    app.setApplicationVersion("1.0.0")
    return app


def main():
    """Main entry point for the PyQt application."""
    app = create_application()
    
    # Create and show main window
    window = MainWindow()
    window.show()
    
    # Log application start
    log_event("application_started", {"component": "PyQt UI"})
    
    # Start event loop
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
