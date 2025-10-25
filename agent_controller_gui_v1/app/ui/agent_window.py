import sys
import threading
import time
import json
import os
from pathlib import Path
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtWidgets import (
    QWidget, QMainWindow, QVBoxLayout, QHBoxLayout, QLabel, 
    QPushButton, QTextEdit, QProgressBar, QFrame, QGridLayout
)

# Import worker components from local core module
from ..core.logger import AppLogger
from ..core.agent_manager_client import AgentManagerClient
from ..core.ollama_client import OllamaClient
from ..core.worker import WorkerPool

class AgentSignals(QObject):
    log = pyqtSignal(str)
    state_changed = pyqtSignal(dict)

class AgentWindow(QMainWindow):
    def __init__(self, project_folder: str, model_name: str = "gpt-oss:20b", agent_name: str = "Agent"):
        super().__init__()
        self.project_folder = project_folder
        self.model_name = model_name
        self.agent_name = agent_name
        self.setWindowTitle(agent_name)
        self.resize(400, 200)
        
        # Initialize signals
        self.signals = AgentSignals()
        self.signals.log.connect(self._append_log)
        self.signals.state_changed.connect(self._update_state)
        
        # Initialize logger
        self.logger = AppLogger(self.signals.log.emit)
        
        # Worker components
        self.worker_pool = None
        self.agent_mgr = None
        self.ollama = None
        self.worker_thread = None
        self.running = False
        
        # Agent state
        self.agent_state = {
            "status": "Initializing",
            "role": "Unknown",
            "task": "None",
            "progress": 0,
            "agent_id": "Unknown"
        }
        
        self.setup_ui()
        # Start worker automatically
        self.start_worker()
    
    def setup_ui(self):
        """Setup the agent window UI"""
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        layout = QVBoxLayout(central_widget)
        
        # Just the log view
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setStyleSheet("""
            QTextEdit {
                background-color: #f8f9fa;
                border: 1px solid #dee2e6;
                border-radius: 4px;
                font-family: 'Courier New', monospace;
                font-size: 11px;
            }
        """)
        layout.addWidget(self.log_view)
        
        # Status update timer
        self.timer = QTimer(self)
        self.timer.setInterval(1000)  # Update every second
        self.timer.timeout.connect(self.update_status)
        self.timer.start()
    
    def start_worker(self):
        """Start the worker thread"""
        if self.running:
            return
        
        try:
            # Initialize components
            self.agent_mgr = AgentManagerClient("http://localhost:3000", self.logger)
            self.ollama = OllamaClient("http://localhost:11434/api/generate", self.model_name, self.logger)
            
            # Create worker pool
            self.worker_pool = WorkerPool(
                project_dir=Path(self.project_folder),
                threads=1,  # Single thread per agent window
                ollama=self.ollama,
                agent_mgr=self.agent_mgr,
                logger=self.logger
            )
            
            # Start worker in separate thread
            self.worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
            self.worker_thread.start()
            
            self.running = True
            self.agent_state["status"] = "Starting"
            self._update_state(self.agent_state)
            
            self.logger.log("Worker started successfully")
            
        except Exception as e:
            self.logger.log(f"Failed to start worker: {e}")
            self.agent_state["status"] = "Error"
            self._update_state(self.agent_state)
    
    def stop_worker(self):
        """Stop the worker thread"""
        if not self.running:
            return
        
        try:
            self.running = False
            
            # Stop worker pool
            if self.worker_pool:
                self.worker_pool.stop()
                self.worker_pool = None
            
            self.agent_state["status"] = "Stopped"
            self._update_state(self.agent_state)
            
            self.logger.log("Worker stopped")
            
        except Exception as e:
            self.logger.log(f"Error stopping worker: {e}")
    
    def _worker_loop(self):
        """Main worker loop"""
        try:
            # Get role and task assignment from agent manager
            assignment = self.agent_mgr.get_assignment()
            if assignment:
                self.agent_state["role"] = assignment.get("role", "Unknown")
                self.agent_state["agent_id"] = assignment.get("agent_id", "Unknown")
                self.agent_state["task"] = assignment.get("task_file", "None")
                self._update_state(self.agent_state)
            
            # Start worker pool
            if self.worker_pool:
                # Look for entrypoint.md in the agent/ folder
                agent_folder = Path(self.project_folder) / "agent"
                entrypoint_path = agent_folder / "entrypoint.md"
                
                if entrypoint_path.exists():
                    entrypoint_content = entrypoint_path.read_text(encoding="utf-8")
                    self.worker_pool.start(entrypoint_content)
                    self.agent_state["status"] = "Running"
                    self._update_state(self.agent_state)
                    self.logger.log(f"Found entrypoint.md at: {entrypoint_path}")
                else:
                    self.logger.log(f"entrypoint.md not found in agent folder: {agent_folder}")
                    self.agent_state["status"] = "Error - No entrypoint in agent/"
                    self._update_state(self.agent_state)
                    return
            
            # Monitor worker status
            while self.running and self.worker_pool:
                time.sleep(1)
                
                # Update task status if available
                try:
                    # Try to get current task from worker pool
                    if hasattr(self.worker_pool, 'active_tasks') and self.worker_pool.active_tasks:
                        current_task = list(self.worker_pool.active_tasks)[0]
                        self.agent_state["task"] = current_task
                        self.agent_state["progress"] = 50  # Placeholder
                        self._update_state(self.agent_state)
                except Exception as e:
                    pass  # Ignore errors in status updates
                
        except Exception as e:
            self.logger.log(f"Worker loop error: {e}")
            self.agent_state["status"] = "Error"
            self._update_state(self.agent_state)
    
    def _append_log(self, message: str):
        """Append message to log view"""
        # Use Qt's thread-safe signal mechanism
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(0, lambda: self._safe_append_log(message))
    
    def _safe_append_log(self, message: str):
        """Thread-safe log append"""
        try:
            self.log_view.append(message)
            # Auto-scroll to bottom
            scrollbar = self.log_view.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())
        except Exception as e:
            print(f"Error appending log: {e}")
    
    def _update_state(self, state: dict):
        """Update the state display - simplified to just log the state"""
        # Just log the state changes instead of updating UI
        status = state.get('status', 'Unknown')
        role = state.get('role', 'Unknown')
        task = state.get('task', 'None')
        self.logger.log(f"State: {status} | Role: {role} | Task: {task}")
    
    def update_status(self):
        """Update status display"""
        # This method is called by the timer to refresh the display
        pass
    
    def closeEvent(self, event):
        """Handle window close event"""
        self.stop_worker()
        event.accept()
