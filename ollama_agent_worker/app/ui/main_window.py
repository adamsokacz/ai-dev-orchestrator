import sys, json, threading
from pathlib import Path
from PyQt6.QtCore import pyqtSignal, QObject
from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QFileDialog, QPlainTextEdit, QSpinBox, QLabel, QLineEdit, QComboBox
from app.core.logger import AppLogger
from app.core.agent_manager_client import AgentManagerClient
from app.core.ollama_client import OllamaClient
from app.core.worker import WorkerPool

APP_NAME = "Ollama Agent Worker"
DEFAULT_OLLAMA_URL = "http://localhost:11434/api/generate"
DEFAULT_MODEL = "gpt-oss:20b"
DEFAULT_AGENT_MGR = "http://localhost:3000"

class Signals(QObject):
    log = pyqtSignal(str)

class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(900, 600)
        self.signals = Signals()
        self.signals.log.connect(self._append_log)
        self.base_dir = Path(__file__).resolve().parents[2]
        self.config_path = self.base_dir / "config.json"
        self.config = self._load_config()

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.project_edit = QLineEdit(self.config.get("last_project_folder",""))
        btn = QPushButton("Select Project Folder")
        btn.clicked.connect(self._select_folder)
        top.addWidget(QLabel("Project Folder:"))
        top.addWidget(self.project_edit, 1)
        top.addWidget(btn)
        layout.addLayout(top)

        # Model selection
        model_layout = QHBoxLayout()
        model_layout.addWidget(QLabel("Ollama Model:"))
        self.model_combo = QComboBox()
        self.model_combo.setEditable(True)
        self.model_combo.setMinimumWidth(200)
        model_layout.addWidget(self.model_combo)
        
        refresh_btn = QPushButton("Refresh Models")
        refresh_btn.clicked.connect(self._refresh_models)
        model_layout.addWidget(refresh_btn)
        
        test_btn = QPushButton("Test Model")
        test_btn.clicked.connect(self._test_model)
        model_layout.addWidget(test_btn)
        layout.addLayout(model_layout)

        # Thread count
        thr = QHBoxLayout()
        self.thread_spin = QSpinBox(); self.thread_spin.setRange(1, 64); self.thread_spin.setValue(int(self.config.get("threads",4)))
        thr.addWidget(QLabel("Threads:")); thr.addWidget(self.thread_spin)
        layout.addLayout(thr)

        ctrl = QHBoxLayout()
        self.start_btn = QPushButton("Start"); self.stop_btn = QPushButton("Stop"); self.stop_btn.setEnabled(False)
        self.start_btn.clicked.connect(self.start_work); self.stop_btn.clicked.connect(self.stop_work)
        ctrl.addWidget(self.start_btn); ctrl.addWidget(self.stop_btn); layout.addLayout(ctrl)

        self.log_view = QPlainTextEdit(); self.log_view.setReadOnly(True); layout.addWidget(self.log_view, 1)

        # Initialize logger after UI is set up
        self.logger = AppLogger(self.signals.log.emit)
        
        # Load available models now that logger is ready
        self._load_available_models()
        
        # Restore selected model from config
        if self.config.get("selected_model"):
            self.model_combo.setCurrentText(self.config["selected_model"])

        # Initialize with default model, will be updated when start_work is called
        self.ollama = None
        self.agent_mgr = AgentManagerClient(DEFAULT_AGENT_MGR, self.logger)
        self.pool = None
        threading.Thread(target=self._connect_agent_mgr, daemon=True).start()

    def _load_config(self):
        try:
            if self.config_path.exists():
                return json.loads(self.config_path.read_text(encoding="utf-8"))
        except Exception:
            pass
        return {}

    def _save_config(self):
        try:
            data = {
                "last_project_folder": self.project_edit.text().strip(), 
                "threads": self.thread_spin.value(),
                "selected_model": self.model_combo.currentText()
            }
            self.config_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        except Exception as e:
            self.logger.log(f"Failed to save config: {e}")

    def _load_available_models(self):
        """Load available Ollama models into the dropdown."""
        try:
            import subprocess
            result = subprocess.run(['ollama', 'list'], capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                models = []
                for line in result.stdout.strip().split('\n')[1:]:  # Skip header
                    if line.strip():
                        model_name = line.split()[0]
                        models.append(model_name)
                
                self.model_combo.clear()
                self.model_combo.addItems(models)
                
                # Set default model from config or use first available
                default_model = self.config.get("selected_model", DEFAULT_MODEL)
                if default_model in models:
                    self.model_combo.setCurrentText(default_model)
                elif models:
                    self.model_combo.setCurrentText(models[0])
                else:
                    self.model_combo.setCurrentText(DEFAULT_MODEL)
                
                self.logger.log(f"Loaded {len(models)} available models")
            else:
                self.logger.log("Failed to get Ollama models, using default")
                self.model_combo.clear()
                self.model_combo.addItem(DEFAULT_MODEL)
                self.model_combo.setCurrentText(DEFAULT_MODEL)
        except Exception as e:
            self.logger.log(f"Error loading models: {e}")
            self.model_combo.clear()
            self.model_combo.addItem(DEFAULT_MODEL)
            self.model_combo.setCurrentText(DEFAULT_MODEL)

    def _refresh_models(self):
        """Refresh the list of available models."""
        self.logger.log("Refreshing available models...")
        self._load_available_models()

    def _test_model(self):
        """Test the selected model."""
        selected_model = self.model_combo.currentText().strip()
        if not selected_model:
            self.logger.log("Please select a model first.")
            return
        
        self.logger.log(f"Testing model: {selected_model}")
        try:
            # Create temporary Ollama client for testing
            test_ollama = OllamaClient(DEFAULT_OLLAMA_URL, selected_model, self.logger)
            response = test_ollama.generate("Hello, this is a test. Please respond with 'Test successful'.")
            self.logger.log(f"Model test response: {response[:100]}...")
            self.logger.log("✓ Model test successful")
        except Exception as e:
            self.logger.log(f"✗ Model test failed: {e}")
            self.logger.log("Please ensure Ollama is running and the model is available.")

    def _select_folder(self):
        d = QFileDialog.getExistingDirectory(self, "Select Project Folder", self.project_edit.text() or str(Path.home()))
        if d:
            self.project_edit.setText(d); self._save_config()

    def _append_log(self, line: str):
        self.log_view.appendPlainText(line.rstrip())

    def _connect_agent_mgr(self):
        try:
            role = self.agent_mgr.get_role()
            self.logger.log(f"Agent Manager role: {role}")
        except Exception as e:
            self.logger.log(f"Agent Manager connect failed: {e}")

    def start_work(self):
        folder = Path(self.project_edit.text().strip())
        if not folder.exists() or not folder.is_dir():
            self.logger.log("Select a valid project folder."); return
        
        # Search recursively for entrypoint.md
        entrypoint = None
        for entrypoint_file in folder.rglob("entrypoint.md"):
            entrypoint = entrypoint_file
            break
        
        if not entrypoint or not entrypoint.exists():
            self.logger.log("entrypoint.md not found in the selected folder or subdirectories."); return

        # Get selected model
        selected_model = self.model_combo.currentText().strip()
        if not selected_model:
            self.logger.log("Please select a model from the dropdown."); return

        self.logger.log(f"Found entrypoint.md at: {entrypoint}")
        self.logger.log(f"Using model: {selected_model}")
        
        # Create Ollama client with selected model
        self.ollama = OllamaClient(DEFAULT_OLLAMA_URL, selected_model, self.logger)
        
        self._save_config()
        self.start_btn.setEnabled(False); self.stop_btn.setEnabled(True)
        threads = self.thread_spin.value()
        self.pool = WorkerPool(project_dir=folder, threads=threads, ollama=self.ollama, agent_mgr=self.agent_mgr, logger=self.logger)
        self.pool.start(entrypoint.read_text(encoding="utf-8"))

    def stop_work(self):
        if self.pool:
            self.pool.stop(); self.pool=None
        self.start_btn.setEnabled(True); self.stop_btn.setEnabled(False)
        self.logger.log("Stopped.")

def launch():
    app = QApplication(sys.argv)
    w = MainWindow(); w.show()
    sys.exit(app.exec())
