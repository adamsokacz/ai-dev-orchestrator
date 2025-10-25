import os
from datetime import datetime
from pathlib import Path

class AppLogger:
    def __init__(self, ui_sink=None):
        self.ui_sink = ui_sink
        self._init_logfile()

    def _init_logfile(self):
        base = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ollama_agent_worker" / "logs"
        base.mkdir(parents=True, exist_ok=True)
        sessions = sorted(base.glob("session_*.log"))
        while len(sessions) >= 10:
            try:
                sessions[0].unlink(missing_ok=True)
            except Exception:
                pass
            sessions = sorted(base.glob("session_*.log"))
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.logfile = base / f"session_{ts}.log"
        self._fh = self.logfile.open("a", encoding="utf-8")

    def log(self, msg: str):
        line = f"[{datetime.now().isoformat(timespec='seconds')}] {msg}"
        try:
            self._fh.write(line + "\\n"); self._fh.flush()
        except Exception:
            pass
        if self.ui_sink:
            self.ui_sink(line)
