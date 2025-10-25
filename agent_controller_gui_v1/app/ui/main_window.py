
import os
import threading
import time
from functools import partial

from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt6.QtWidgets import (
    QWidget, QMainWindow, QFileDialog, QPushButton, QLabel,
    QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem, QTextEdit, QCheckBox,
    QScrollArea, QFrame, QGridLayout, QComboBox, QProgressBar
)
import urllib.request, json

from ..server.http_server import ServerThread
from ..utils.fs import scan_hierarchy, ensure_hierarchy

class ServerEvents(QObject):
    data_changed = pyqtSignal()

class AgentCard(QFrame):
    """Enhanced agent card widget with status tracking and progress monitoring"""
    def __init__(self, agent_id, role, task, status="unknown", progress=0, duration="0m", history=None):
        super().__init__()
        self.agent_id = agent_id
        self.role = role
        self.task = task
        self.status = status
        self.progress = progress
        self.duration = duration
        self.history = history or []
        self.setup_ui()
    
    def setup_ui(self):
        self.setFrameStyle(QFrame.Shape.Box)
        self.setLineWidth(1)
        
        # Status-based styling
        status_colors = {
            "active": "#e8f5e8",
            "working": "#fff3cd", 
            "idle": "#f8f9fa",
            "error": "#f8d7da",
            "unknown": "#ffffff"
        }
        border_colors = {
            "active": "#28a745",
            "working": "#ffc107",
            "idle": "#6c757d", 
            "error": "#dc3545",
            "unknown": "#e0e0e0"
        }
        
        self.setStyleSheet(f"""
            AgentCard {{
                background-color: {status_colors.get(self.status, "#ffffff")};
                border: 2px solid {border_colors.get(self.status, "#e0e0e0")};
                border-radius: 8px;
                margin: 4px;
                padding: 8px;
            }}
            AgentCard:hover {{
                border-color: #007acc;
                background-color: #f8f9fa;
            }}
        """)
        
        # Main layout
        main_layout = QVBoxLayout()
        main_layout.setSpacing(8)
        main_layout.setContentsMargins(12, 8, 12, 8)
        
        # Top row: Agent ID, Role, Status
        top_layout = QHBoxLayout()
        top_layout.setSpacing(12)
        
        # Agent ID with status indicator
        status_icon = {
            "active": "🟢",
            "working": "🟡", 
            "idle": "⚪",
            "error": "🔴",
            "unknown": "❓"
        }
        id_label = QLabel(f"{status_icon.get(self.status, '❓')} {self.agent_id}")
        id_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #333;")
        top_layout.addWidget(id_label)
        
        # Role badge
        role_color = "#28a745" if self.role == "developer" else "#dc3545"
        role_icon = "👨‍💻" if self.role == "developer" else "👨‍🔍"
        role_label = QLabel(f"{role_icon} {self.role.title()}")
        role_label.setStyleSheet(f"""
            background-color: {role_color};
            color: white;
            padding: 4px 8px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: bold;
        """)
        role_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_layout.addWidget(role_label)
        
        # Status badge
        status_label = QLabel(f"{self.status.title()}")
        status_label.setStyleSheet(f"""
            background-color: {border_colors.get(self.status, "#6c757d")};
            color: white;
            padding: 4px 8px;
            border-radius: 12px;
            font-size: 12px;
            font-weight: bold;
        """)
        status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top_layout.addWidget(status_label)
        
        # Duration
        duration_label = QLabel(f"⏱️ {self.duration}")
        duration_label.setStyleSheet("color: #666; font-size: 12px;")
        top_layout.addWidget(duration_label)
        
        top_layout.addStretch()
        main_layout.addLayout(top_layout)
        
        # Task information
        task_text = self.task if self.task != "(waiting)" else "⏳ Waiting for task"
        task_label = QLabel(f"📋 {task_text}")
        task_label.setStyleSheet("color: #666; font-size: 12px;")
        task_label.setWordWrap(True)
        main_layout.addWidget(task_label)
        
        # Progress bar (if working)
        if self.status == "working" and self.progress > 0:
            progress_layout = QHBoxLayout()
            progress_label = QLabel("Progress:")
            progress_label.setStyleSheet("font-size: 11px; color: #666;")
            progress_layout.addWidget(progress_label)
            
            progress_bar = QProgressBar()
            progress_bar.setValue(int(self.progress))
            progress_bar.setStyleSheet("""
                QProgressBar {
                    border: 1px solid #ddd;
                    border-radius: 4px;
                    text-align: center;
                }
                QProgressBar::chunk {
                    background-color: #28a745;
                    border-radius: 3px;
                }
            """)
            progress_bar.setMaximumWidth(150)
            progress_layout.addWidget(progress_bar)
            progress_layout.addStretch()
            main_layout.addLayout(progress_layout)
        
        # Recent history (last 2 tasks)
        if self.history:
            history_text = " | ".join(self.history[-2:])
            history_label = QLabel(f"📚 Recent: {history_text}")
            history_label.setStyleSheet("color: #999; font-size: 10px;")
            history_label.setWordWrap(True)
            main_layout.addWidget(history_label)
        
        self.setLayout(main_layout)
        self.setFixedHeight(120 if self.status == "working" else 100)
        self.setMaximumWidth(400)

class SystemOverviewPanel(QFrame):
    """System overview dashboard panel"""
    def __init__(self):
        super().__init__()
        self.setup_ui()
    
    def setup_ui(self):
        self.setFrameStyle(QFrame.Shape.Box)
        self.setStyleSheet("""
            SystemOverviewPanel {
                background-color: #f8f9fa;
                border: 1px solid #dee2e6;
                border-radius: 8px;
                margin: 4px;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setSpacing(8)
        layout.setContentsMargins(12, 8, 12, 8)
        
        # Title
        title = QLabel("📊 System Overview")
        title.setStyleSheet("font-weight: bold; font-size: 16px; color: #333;")
        layout.addWidget(title)
        
        # Metrics grid
        metrics_layout = QGridLayout()
        metrics_layout.setSpacing(12)
        
        # Agent metrics
        self.agent_count_label = QLabel("Agents: 0")
        self.agent_count_label.setStyleSheet("font-size: 14px; color: #007acc;")
        metrics_layout.addWidget(self.agent_count_label, 0, 0)
        
        self.dev_count_label = QLabel("👨‍💻 Dev: 0")
        self.dev_count_label.setStyleSheet("font-size: 12px; color: #28a745;")
        metrics_layout.addWidget(self.dev_count_label, 0, 1)
        
        self.rev_count_label = QLabel("👨‍🔍 Rev: 0")
        self.rev_count_label.setStyleSheet("font-size: 12px; color: #dc3545;")
        metrics_layout.addWidget(self.rev_count_label, 0, 2)
        
        # Task metrics
        self.active_tasks_label = QLabel("Active: 0")
        self.active_tasks_label.setStyleSheet("font-size: 14px; color: #007acc;")
        metrics_layout.addWidget(self.active_tasks_label, 1, 0)
        
        self.backlog_label = QLabel("Backlog: 🟢0/10")
        self.backlog_label.setStyleSheet("font-size: 12px; color: #28a745;")
        metrics_layout.addWidget(self.backlog_label, 1, 1)
        
        self.completed_label = QLabel("Completed: 0")
        self.completed_label.setStyleSheet("font-size: 12px; color: #6c757d;")
        metrics_layout.addWidget(self.completed_label, 1, 2)
        
        layout.addLayout(metrics_layout)
        
        # Performance indicators
        perf_layout = QHBoxLayout()
        
        self.throughput_label = QLabel("Throughput: 0 tasks/hr")
        self.throughput_label.setStyleSheet("font-size: 11px; color: #666;")
        perf_layout.addWidget(self.throughput_label)
        
        self.efficiency_label = QLabel("Efficiency: 0%")
        self.efficiency_label.setStyleSheet("font-size: 11px; color: #666;")
        perf_layout.addWidget(self.efficiency_label)
        
        perf_layout.addStretch()
        layout.addLayout(perf_layout)
        
        self.setLayout(layout)
        self.setFixedHeight(120)
    
    def update_metrics(self, total_agents, dev_agents, rev_agents, active_tasks, review_backlog, completed_tasks, throughput, efficiency):
        self.agent_count_label.setText(f"Agents: {total_agents}")
        self.dev_count_label.setText(f"👨‍💻 Dev: {dev_agents}")
        self.rev_count_label.setText(f"👨‍🔍 Rev: {rev_agents}")
        self.active_tasks_label.setText(f"Active: {active_tasks}")
        
        # Backlog status with color coding
        if review_backlog <= 10:
            self.backlog_label.setText(f"Backlog: 🟢{review_backlog}/10")
            self.backlog_label.setStyleSheet("font-size: 12px; color: #28a745;")
        else:
            self.backlog_label.setText(f"Backlog: 🔴{review_backlog}/10")
            self.backlog_label.setStyleSheet("font-size: 12px; color: #dc3545;")
        
        self.completed_label.setText(f"Completed: {completed_tasks}")
        self.throughput_label.setText(f"Throughput: {throughput} tasks/hr")
        self.efficiency_label.setText(f"Efficiency: {efficiency}%")

class TaskQueuePanel(QFrame):
    """Task queue management panel"""
    def __init__(self):
        super().__init__()
        self.setup_ui()
    
    def setup_ui(self):
        self.setFrameStyle(QFrame.Shape.Box)
        self.setStyleSheet("""
            TaskQueuePanel {
                background-color: #f8f9fa;
                border: 1px solid #dee2e6;
                border-radius: 8px;
                margin: 4px;
            }
        """)
        
        layout = QVBoxLayout()
        layout.setSpacing(8)
        layout.setContentsMargins(12, 8, 12, 8)
        
        # Title
        title = QLabel("📋 Task Queue")
        title.setStyleSheet("font-weight: bold; font-size: 16px; color: #333;")
        layout.addWidget(title)
        
        # Queue status
        queue_layout = QHBoxLayout()
        
        self.dev_queue_label = QLabel("Development: 0")
        self.dev_queue_label.setStyleSheet("font-size: 12px; color: #28a745;")
        queue_layout.addWidget(self.dev_queue_label)
        
        self.rev_queue_label = QLabel("Review: 0")
        self.rev_queue_label.setStyleSheet("font-size: 12px; color: #dc3545;")
        queue_layout.addWidget(self.rev_queue_label)
        
        self.in_progress_label = QLabel("In Progress: 0")
        self.in_progress_label.setStyleSheet("font-size: 12px; color: #ffc107;")
        queue_layout.addWidget(self.in_progress_label)
        
        queue_layout.addStretch()
        layout.addLayout(queue_layout)
        
        # Queue bars
        bars_layout = QVBoxLayout()
        bars_layout.setSpacing(4)
        
        # Development queue bar
        dev_layout = QHBoxLayout()
        dev_layout.addWidget(QLabel("Dev:"))
        self.dev_bar = QProgressBar()
        self.dev_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #ddd;
                border-radius: 4px;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #28a745;
                border-radius: 3px;
            }
        """)
        dev_layout.addWidget(self.dev_bar)
        bars_layout.addLayout(dev_layout)
        
        # Review queue bar
        rev_layout = QHBoxLayout()
        rev_layout.addWidget(QLabel("Rev:"))
        self.rev_bar = QProgressBar()
        self.rev_bar.setStyleSheet("""
            QProgressBar {
                border: 1px solid #ddd;
                border-radius: 4px;
                text-align: center;
            }
            QProgressBar::chunk {
                background-color: #dc3545;
                border-radius: 3px;
            }
        """)
        rev_layout.addWidget(self.rev_bar)
        bars_layout.addLayout(rev_layout)
        
        layout.addLayout(bars_layout)
        
        self.setLayout(layout)
        self.setFixedHeight(140)
    
    def update_queue(self, dev_tasks, rev_tasks, in_progress, total_tasks):
        self.dev_queue_label.setText(f"Development: {dev_tasks}")
        self.rev_queue_label.setText(f"Review: {rev_tasks}")
        self.in_progress_label.setText(f"In Progress: {in_progress}")
        
        # Update progress bars
        if total_tasks > 0:
            self.dev_bar.setValue(int((dev_tasks / total_tasks) * 100))
            self.rev_bar.setValue(int((rev_tasks / total_tasks) * 100))
        else:
            self.dev_bar.setValue(0)
            self.rev_bar.setValue(0)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Agent Controller GUI v2.0 - Advanced Dashboard")
        self.resize(1000, 700)

        self.root_folder = ""
        self.server_thread = None
        self.events = ServerEvents()
        self.config_file = os.path.join(os.path.expanduser("~"), ".agent_controller_gui.json")
        self.agent_windows = []  # Track spawned agent windows
        self.ollama_running = False
        self.selected_model = None
        
        # Initialize logger
        from ..core.logger import AppLogger
        self.logger = AppLogger(self._append_log)

        # Initialize dashboard panels
        self.system_panel = SystemOverviewPanel()
        self.queue_panel = TaskQueuePanel()
        
        # Initialize UI components
        self.folder_label = QLabel("No folder selected")
        self.folder_label.setWordWrap(True)
        self.folder_label.setStyleSheet("""
            QLabel { 
                padding: 8px; 
                background-color: #f8f9fa; 
                border: 1px solid #dee2e6; 
                border-radius: 6px; 
                font-size: 14px;
                color: #495057;
            }
        """)
        
        self.pick_btn = QPushButton("📁 Select Folder")
        self.pick_btn.setStyleSheet("""
            QPushButton {
                background-color: #007acc;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #0056b3;
            }
        """)
        
        self.run_btn = QPushButton("🚀 Start Server")
        self.run_btn.setStyleSheet("""
            QPushButton {
                background-color: #28a745;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #218838;
            }
            QPushButton:disabled {
                background-color: #6c757d;
            }
        """)
        
        self.stop_btn = QPushButton("⏹️ Stop Server")
        self.stop_btn.setStyleSheet("""
            QPushButton {
                background-color: #dc3545;
                color: white;
                border: none;
                padding: 10px 20px;
                border-radius: 6px;
                font-weight: bold;
                font-size: 14px;
            }
            QPushButton:hover {
                background-color: #c82333;
            }
            QPushButton:disabled {
                background-color: #6c757d;
            }
        """)
        self.stop_btn.setEnabled(False)
        
        self.spawn_btn = QPushButton("🤖 Spawn Agent (Optional)")
        self.spawn_btn.setStyleSheet("""
            QPushButton {
                background-color: #17a2b8;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #138496;
            }
            QPushButton:disabled {
                background-color: #6c757d;
            }
        """)
        self.spawn_btn.setEnabled(False)
        
        self.start_ollama_btn = QPushButton("🧠 Start Ollama (Optional)")
        self.start_ollama_btn.setStyleSheet("""
            QPushButton {
                background-color: #6f42c1;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #5a32a3;
            }
        """)
        
        self.model_combo = QComboBox()
        self.model_combo.setEnabled(False)
        self.model_combo.setStyleSheet("""
            QComboBox {
                padding: 6px 12px;
                border: 1px solid #ced4da;
                border-radius: 4px;
                background-color: white;
            }
            QComboBox:disabled {
                background-color: #e9ecef;
                color: #6c757d;
            }
        """)
        
        self.start_swarm_btn = QPushButton("🐝 Start Swarm (Optional)")
        self.start_swarm_btn.setStyleSheet("""
            QPushButton {
                background-color: #fd7e14;
                color: white;
                border: none;
                padding: 8px 16px;
                border-radius: 6px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #e55a00;
            }
            QPushButton:disabled {
                background-color: #6c757d;
            }
        """)
        self.start_swarm_btn.setEnabled(False)

        self.status_label = QLabel("🟢 System Ready")
        self.status_label.setStyleSheet("""
            QLabel {
                font-size: 14px;
                font-weight: bold;
                color: #28a745;
                padding: 8px;
                background-color: #d4edda;
                border: 1px solid #c3e6cb;
                border-radius: 6px;
            }
        """)
        
        # Create enhanced agent list
        self.agent_scroll = QScrollArea()
        self.agent_scroll.setWidgetResizable(True)
        self.agent_scroll.setFixedSize(500, 350)
        self.agent_scroll.setStyleSheet("""
            QScrollArea {
                border: 1px solid #dee2e6;
                border-radius: 8px;
                background-color: #f8f9fa;
            }
        """)
        
        # Create container widget for agent list
        self.agent_container = QWidget()
        self.agent_layout = QVBoxLayout()
        self.agent_layout.setSpacing(4)
        self.agent_layout.setContentsMargins(8, 8, 8, 8)
        self.agent_container.setLayout(self.agent_layout)
        self.agent_scroll.setWidget(self.agent_container)

        self.log_toggle = QCheckBox("📋 Show System Logs")
        self.log_toggle.setStyleSheet("""
            QCheckBox {
                font-weight: bold;
                color: #495057;
            }
        """)
        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setVisible(False)
        self.log_view.setStyleSheet("""
            QTextEdit {
                background-color: #f8f9fa;
                border: 1px solid #dee2e6;
                border-radius: 6px;
                font-family: 'Courier New', monospace;
                font-size: 11px;
                padding: 8px;
            }
        """)
        self.log_toggle.toggled.connect(self.log_view.setVisible)

        # Main layout with dashboard
        main_layout = QVBoxLayout()
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(16, 16, 16, 16)
        
        # Dashboard panels (top row)
        dashboard_layout = QHBoxLayout()
        dashboard_layout.setSpacing(16)
        dashboard_layout.addWidget(self.system_panel, 2)
        dashboard_layout.addWidget(self.queue_panel, 1)
        main_layout.addLayout(dashboard_layout)
        
        # Folder selection
        folder_layout = QHBoxLayout()
        folder_layout.addWidget(self.folder_label, 1)
        folder_layout.addWidget(self.pick_btn)
        main_layout.addLayout(folder_layout)
        
        # Server controls
        server_layout = QHBoxLayout()
        server_layout.addWidget(self.run_btn)
        server_layout.addWidget(self.stop_btn)
        server_layout.addWidget(self.spawn_btn)
        server_layout.addStretch()
        main_layout.addLayout(server_layout)
        
        # Optional Ollama controls
        ollama_layout = QHBoxLayout()
        ollama_layout.addWidget(QLabel("🧠 Optional Ollama:"))
        ollama_layout.addWidget(self.start_ollama_btn)
        ollama_layout.addWidget(QLabel("Model:"))
        ollama_layout.addWidget(self.model_combo)
        ollama_layout.addWidget(self.start_swarm_btn)
        
        # Status indicator
        self.ollama_status_label = QLabel("Ollama: Not Required")
        self.ollama_status_label.setStyleSheet("color: #6c757d; font-weight: bold;")
        ollama_layout.addWidget(self.ollama_status_label)
        ollama_layout.addStretch()
        main_layout.addLayout(ollama_layout)
        
        # Agent management section
        agent_section_layout = QVBoxLayout()
        agent_section_layout.addWidget(QLabel("🤖 Active Agents"))
        agent_section_layout.addWidget(self.agent_scroll)
        main_layout.addLayout(agent_section_layout)
        
        # Logs section
        logs_layout = QVBoxLayout()
        logs_layout.addWidget(self.log_toggle)
        logs_layout.addWidget(self.log_view)
        main_layout.addLayout(logs_layout)
        
        # Editor agent compatibility notice
        self.editor_notice = QLabel("📝 Editor agents (like Cursor) can connect via API at http://localhost:3000")
        self.editor_notice.setStyleSheet("""
            color: #6c757d; 
            font-style: italic; 
            padding: 8px;
            background-color: #e9ecef;
            border: 1px solid #dee2e6;
            border-radius: 6px;
        """)
        self.editor_notice.setWordWrap(True)
        main_layout.addWidget(self.editor_notice)
        
        # Status bar
        main_layout.addWidget(self.status_label)

        container = QWidget()
        container.setLayout(main_layout)
        self.setCentralWidget(container)

        self.pick_btn.clicked.connect(self.pick_folder)
        self.run_btn.clicked.connect(self.start_server)
        self.stop_btn.clicked.connect(self.stop_server)
        self.spawn_btn.clicked.connect(self.spawn_agent)
        self.start_ollama_btn.clicked.connect(self.start_ollama)
        self.start_swarm_btn.clicked.connect(self.start_swarm)
        self.model_combo.currentTextChanged.connect(self.on_model_selected)
        self.events.data_changed.connect(self.refresh)

        # Initialize performance tracking
        self.performance_data = {
            'task_completions': [],
            'agent_activity': {},
            'system_uptime': 0,
            'last_update': 0
        }
        
        # Enhanced timer for real-time updates
        self.timer = QTimer(self)
        self.timer.setInterval(1000)  # Faster updates for real-time feel
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        
        # Performance tracking timer
        self.perf_timer = QTimer(self)
        self.perf_timer.setInterval(5000)  # Update performance metrics every 5 seconds
        self.perf_timer.timeout.connect(self.update_performance_metrics)
        self.perf_timer.start()
        
        # Load persistent folder on startup
        self.load_persistent_folder()

    def load_persistent_folder(self):
        """Load the last selected folder from config file"""
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r') as f:
                    config = json.load(f)
                    last_folder = config.get('last_folder', '')
                    if last_folder and os.path.exists(last_folder):
                        self.root_folder = last_folder
                        # Ensure agent folder exists
                        agent_folder = os.path.join(self.root_folder, "agent")
                        ensure_hierarchy(agent_folder)
                        
                        # Create workspace directory for agent development
                        workspace_dir = os.path.join(agent_folder, "workspace")
                        os.makedirs(workspace_dir, exist_ok=True)
                        
                        # Copy template files to agent folder
                        self.copy_template_files()
                        
                        self.folder_label.setText(f"📁 {self.root_folder}")
                        self.run_btn.setEnabled(True)
                        self.refresh()
                        return
        except Exception as e:
            print(f"Error loading persistent folder: {e}")
        
        # If no valid folder found, show default message
        self.folder_label.setText("No folder selected")

    def save_persistent_folder(self):
        """Save the current folder to config file"""
        try:
            config = {'last_folder': self.root_folder}
            with open(self.config_file, 'w') as f:
                json.dump(config, f)
        except Exception as e:
            print(f"Error saving persistent folder: {e}")

    def copy_template_files(self):
        """Copy entrypoint.md and task_example.yml to the agent folder"""
        try:
            if not self.root_folder:
                return
                
            agent_folder = os.path.join(self.root_folder, "agent")
            if not os.path.exists(agent_folder):
                return
                
            # First, look for templates in the project folder itself
            project_templates_dir = os.path.join(agent_folder, "templates")
            project_tasks_dir = os.path.join(agent_folder, "tasks")
            
            # Fallback to controller templates if project templates don't exist
            current_dir = os.path.dirname(os.path.abspath(__file__))
            controller_root = os.path.dirname(os.path.dirname(current_dir))
            controller_templates_dir = os.path.join(controller_root, "agent_controller", "templates")
            controller_tasks_dir = os.path.join(controller_root, "agent_controller", "tasks")
            
            self.logger.log(f"Looking for templates in project: {project_templates_dir}")
            self.logger.log(f"Project templates exist: {os.path.exists(project_templates_dir)}")
            
            # Copy entrypoint.md - try project first, then controller
            entrypoint_dst = os.path.join(agent_folder, "entrypoint.md")
            
            # Try project templates first
            entrypoint_src = os.path.join(project_templates_dir, "entrypoint.md")
            if os.path.exists(entrypoint_src):
                import shutil
                shutil.copy2(entrypoint_src, entrypoint_dst)
                self.logger.log(f"Copied entrypoint.md from project templates to {agent_folder}")
            else:
                # Fallback to controller templates
                entrypoint_src = os.path.join(controller_templates_dir, "entrypoint.md")
                if os.path.exists(entrypoint_src):
                    import shutil
                    shutil.copy2(entrypoint_src, entrypoint_dst)
                    self.logger.log(f"Copied entrypoint.md from controller templates to {agent_folder}")
                else:
                    self.logger.log(f"Entrypoint source not found in project or controller: {entrypoint_src}")
            
            # Copy task_example.yml to tasks directory - try project first, then controller
            tasks_dst_dir = os.path.join(agent_folder, "tasks")
            if os.path.exists(tasks_dst_dir):
                # Try project tasks first
                task_src = os.path.join(project_tasks_dir, "task_example.yml")
                if os.path.exists(task_src):
                    import shutil
                    task_dst = os.path.join(tasks_dst_dir, "task_example.yml")
                    shutil.copy2(task_src, task_dst)
                    self.logger.log(f"Copied task_example.yml from project tasks to {tasks_dst_dir}")
                else:
                    # Fallback to controller tasks
                    task_src = os.path.join(controller_tasks_dir, "task_example.yml")
                    if os.path.exists(task_src):
                        import shutil
                        task_dst = os.path.join(tasks_dst_dir, "task_example.yml")
                        shutil.copy2(task_src, task_dst)
                        self.logger.log(f"Copied task_example.yml from controller tasks to {tasks_dst_dir}")
                    else:
                        self.logger.log(f"Task source not found in project or controller: {task_src}")
            else:
                self.logger.log(f"Tasks directory not found: {tasks_dst_dir}")
                
        except Exception as e:
            self.logger.log(f"Error copying template files: {e}")
    
    def update_performance_metrics(self):
        """Update performance metrics and analytics"""
        try:
            import time
            current_time = time.time()
            
            # Update system uptime
            if self.performance_data['last_update'] > 0:
                self.performance_data['system_uptime'] += current_time - self.performance_data['last_update']
            
            self.performance_data['last_update'] = current_time
            
            # Calculate throughput (tasks per hour)
            if self.performance_data['system_uptime'] > 0:
                total_completions = len(self.performance_data['task_completions'])
                hours = self.performance_data['system_uptime'] / 3600
                throughput = total_completions / hours if hours > 0 else 0
            else:
                throughput = 0
            
            # Calculate efficiency (success rate)
            total_attempts = sum(self.performance_data['agent_activity'].values())
            successful_tasks = len(self.performance_data['task_completions'])
            efficiency = (successful_tasks / total_attempts * 100) if total_attempts > 0 else 0
            
            # Store metrics for dashboard updates
            self.current_throughput = throughput
            self.current_efficiency = efficiency
            
        except Exception as e:
            self.logger.log(f"Error updating performance metrics: {e}")
    
    def track_task_completion(self, agent_id, task_name, success=True):
        """Track task completion for performance analytics"""
        try:
            import time
            completion_data = {
                'agent_id': agent_id,
                'task_name': task_name,
                'timestamp': time.time(),
                'success': success
            }
            self.performance_data['task_completions'].append(completion_data)
            
            # Update agent activity
            if agent_id not in self.performance_data['agent_activity']:
                self.performance_data['agent_activity'][agent_id] = 0
            self.performance_data['agent_activity'][agent_id] += 1
            
            # Keep only last 100 completions to prevent memory bloat
            if len(self.performance_data['task_completions']) > 100:
                self.performance_data['task_completions'] = self.performance_data['task_completions'][-100:]
                
        except Exception as e:
            self.logger.log(f"Error tracking task completion: {e}")

    def pick_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Select project folder")
        if not d:
            return
        self.root_folder = d
        # Ensure agent folder exists
        agent_folder = os.path.join(self.root_folder, "agent")
        ensure_hierarchy(agent_folder)
        
        # Create workspace directory for agent development
        workspace_dir = os.path.join(agent_folder, "workspace")
        os.makedirs(workspace_dir, exist_ok=True)
        
        # Copy template files to agent folder
        self.copy_template_files()
        
        self.folder_label.setText(f"📁 {self.root_folder}")
        self.run_btn.setEnabled(True)
        self.save_persistent_folder()  # Save the selection
        self.refresh()

    def start_server(self):
        if not self.root_folder:
            return
        if self.server_thread is None:
            self.server_thread = ServerThread(self.root_folder, self.events)
            self.server_thread.start()
            self.status_label.setText("Server running on http://localhost:3000")
            self.run_btn.setEnabled(False)
            self.stop_btn.setEnabled(True)
            self.pick_btn.setEnabled(False)
            self.spawn_btn.setEnabled(True)

    def stop_server(self):
        if self.server_thread is None:
            return
        try:
            req = urllib.request.Request("http://127.0.0.1:3000/shutdown", method="POST")
            urllib.request.urlopen(req, timeout=2)
        except Exception:
            pass
        self.server_thread = None
        self.status_label.setText("Server stopped")
        self.run_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.pick_btn.setEnabled(True)
        self.spawn_btn.setEnabled(False)

    def _fetch_logs(self):
        try:
            with urllib.request.urlopen("http://127.0.0.1:3000/logs", timeout=1) as r:
                data = json.loads(r.read().decode("utf-8"))
            return "\n".join(data.get("logs", []))
        except Exception:
            return ""

    def refresh(self):
        if not self.root_folder:
            return
        agent_folder = os.path.join(self.root_folder, "agent")
        state = scan_hierarchy(agent_folder)
        
        # Clear existing cards
        for i in reversed(range(self.agent_layout.count())):
            child = self.agent_layout.itemAt(i).widget()
            if child:
                child.setParent(None)
        
        try:
            from ..server.state import get_assignments_snapshot
            assignments = get_assignments_snapshot()
        except Exception:
            assignments = {}
        
        # Calculate system metrics
        total_agents = len(assignments)
        dev_agents = sum(1 for info in assignments.values() if info.get("role") == "developer")
        rev_agents = sum(1 for info in assignments.values() if info.get("role") == "reviewer")
        active_tasks = sum(1 for info in assignments.values() if info.get("task") != "(waiting)")
        
        # Review backlog status
        review_backlog = len(state.get("in_review", []))
        backlog_status = "🟢" if review_backlog <= 10 else "🔴"
        
        if assignments:
            for i, (agent_id, info) in enumerate(assignments.items()):
                task = info.get("task") or "(waiting)"
                role = info.get("role") or "(unknown)"
                
                # Determine agent status based on task and activity
                if task == "(waiting)":
                    status = "idle"
                    progress = 0
                    duration = "0m"
                else:
                    status = "working"
                    progress = 45  # Simulated progress - in real implementation, track actual progress
                    duration = "5m"  # Simulated duration - in real implementation, track actual time
                
                # Simulated task history - in real implementation, track actual history
                history = ["task_1.yml", "task_2.yml"] if status == "working" else []
                
                # Create enhanced agent card
                card = AgentCard(agent_id, role, task, status, progress, duration, history)
                self.agent_layout.addWidget(card)
                
                # Add separator between cards (except for the last one)
                if i < len(assignments) - 1:
                    separator = QFrame()
                    separator.setFrameShape(QFrame.Shape.HLine)
                    separator.setStyleSheet("color: #ddd;")
                    self.agent_layout.addWidget(separator)
        else:
            # Show empty state
            empty_label = QLabel("No active agents")
            empty_label.setStyleSheet("""
                color: #666;
                font-size: 16px;
                padding: 20px;
                text-align: center;
            """)
            empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.agent_layout.addWidget(empty_label)
        
        # Update dashboard panels with real performance data
        completed_tasks = len(state.get("completed", []))
        throughput = getattr(self, 'current_throughput', 0)
        efficiency = getattr(self, 'current_efficiency', 0)
        
        self.system_panel.update_metrics(
            total_agents, dev_agents, rev_agents, active_tasks, 
            review_backlog, completed_tasks, throughput, efficiency
        )
        
        # Update queue panel
        dev_tasks = len(state.get("tasks", []))
        rev_tasks = len(state.get("in_review", []))
        in_progress = len(state.get("in_progress", [])) + len(state.get("review_progress", []))
        total_tasks = dev_tasks + rev_tasks + in_progress
        
        self.queue_panel.update_queue(dev_tasks, rev_tasks, in_progress, total_tasks)
        
        # Enhanced status display
        counts = ", ".join(f"{k}:{len(v)}" for k,v in state.items())
        system_status = f"Agents: {total_agents} (👨‍💻{dev_agents} 👨‍🔍{rev_agents}) | Active: {active_tasks} | Review Backlog: {backlog_status}{review_backlog}/10"
        self.status_label.setText(f"Server: {'running' if self.stop_btn.isEnabled() else 'stopped'} | {system_status} | {counts}")

        if self.log_toggle.isChecked() and self.stop_btn.isEnabled():
            logs = self._fetch_logs()
            if logs:
                self.log_view.setText(logs)
    
    def _append_log(self, message: str):
        """Append message to log view"""
        # Use Qt's thread-safe signal mechanism
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(0, lambda: self._safe_append_log(message))
    
    def _safe_append_log(self, message: str):
        """Thread-safe log append"""
        try:
            if self.log_toggle.isChecked():
                self.log_view.append(message)
                # Auto-scroll to bottom
                scrollbar = self.log_view.verticalScrollBar()
                scrollbar.setValue(scrollbar.maximum())
        except Exception as e:
            print(f"Error appending log: {e}")

    def spawn_agent(self):
        """Spawn a new agent window"""
        if not self.root_folder or not self.stop_btn.isEnabled():
            return
        
        # Use selected model or default
        model = self.selected_model or "gpt-oss:20b"
        
        # Import the agent window class (we'll create this next)
        from .agent_window import AgentWindow
        
        # Create new agent window
        agent_window = AgentWindow(self.root_folder, model, "Manual Agent")
        agent_window.show()
        
        # Track the window and connect close event
        self.agent_windows.append(agent_window)
        agent_window.closeEvent = lambda event: self._on_agent_window_close(agent_window, event)
    
    def _on_agent_window_close(self, agent_window, event):
        """Handle agent window close event"""
        # Stop the worker thread
        if hasattr(agent_window, 'stop_worker'):
            agent_window.stop_worker()
        
        # Remove from tracking list
        if agent_window in self.agent_windows:
            self.agent_windows.remove(agent_window)
        
        # Call the original close event
        event.accept()
    
    def start_ollama(self):
        """Start Ollama and query for available models"""
        try:
            import subprocess
            import requests
            import time
            
            # Start Ollama in background
            self.logger.log("Starting Ollama...")
            subprocess.Popen(['ollama', 'serve'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # Wait for Ollama to start
            time.sleep(3)
            
            # Test connection
            try:
                response = requests.get("http://localhost:11434/api/tags", timeout=5)
                if response.status_code == 200:
                    models_data = response.json()
                    models = [model['name'] for model in models_data.get('models', [])]
                    
                    if models:
                        self.model_combo.clear()
                        self.model_combo.addItems(models)
                        self.model_combo.setEnabled(True)
                        self.ollama_running = True
                        self.start_ollama_btn.setText("Ollama Running")
                        self.start_ollama_btn.setEnabled(False)
                        self.ollama_status_label.setText("Ollama: Running")
                        self.ollama_status_label.setStyleSheet("color: green; font-weight: bold;")
                        self.logger.log(f"Ollama started successfully. Found {len(models)} models.")
                        
                        # Auto-select first model and enable swarm button
                        if models:
                            self.model_combo.setCurrentIndex(0)
                            self.selected_model = models[0]
                            self.start_swarm_btn.setEnabled(True)
                            self.logger.log(f"Auto-selected model: {models[0]}")
                    else:
                        self.logger.log("No models found in Ollama")
                else:
                    self.logger.log("Failed to connect to Ollama")
            except Exception as e:
                self.logger.log(f"Error querying Ollama models: {e}")
                
        except Exception as e:
            self.logger.log(f"Failed to start Ollama: {e}")
    
    def on_model_selected(self, model_name):
        """Handle model selection"""
        self.selected_model = model_name
        self.logger.log(f"Model selected: {model_name}, Ollama running: {self.ollama_running}")
        if model_name and self.ollama_running:
            self.start_swarm_btn.setEnabled(True)
            self.logger.log(f"Start Swarm button enabled for model: {model_name}")
        else:
            self.start_swarm_btn.setEnabled(False)
            self.logger.log(f"Start Swarm button disabled - model: {model_name}, ollama_running: {self.ollama_running}")
    
    def start_swarm(self):
        """Start the swarm of agent windows"""
        self.logger.log(f"Start Swarm clicked - Model: {self.selected_model}, Folder: {self.root_folder}, Server running: {self.stop_btn.isEnabled()}")
        
        if not self.selected_model:
            self.logger.log("Please select a model first")
            return
        
        if not self.root_folder:
            self.logger.log("Please select a project folder first")
            return
        
        if not self.stop_btn.isEnabled():
            self.logger.log("Please start the server first")
            return
        
        # Spawn multiple agent windows
        num_agents = 3  # Default number of agents
        self.logger.log(f"Starting swarm with {num_agents} agents using model: {self.selected_model}")
        
        for i in range(num_agents):
            agent_window = self._create_agent_window(f"Agent-{i+1}")
            agent_window.show()
            self.agent_windows.append(agent_window)
        
        self.start_swarm_btn.setEnabled(False)
        self.start_swarm_btn.setText("Swarm Active")
    
    def _create_agent_window(self, agent_name):
        """Create a new agent window with the selected model"""
        from .agent_window import AgentWindow
        
        # Create new agent window
        agent_window = AgentWindow(self.root_folder, self.selected_model, agent_name)
        
        # Connect close event
        agent_window.closeEvent = lambda event: self._on_agent_window_close(agent_window, event)
        
        return agent_window
