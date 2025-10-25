"""Enhanced structured logging and metrics functionality."""

from __future__ import annotations

import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass, field
from enum import Enum

from .logging_util import log_event as basic_log_event


class LogLevel(Enum):
    """Log level enumeration."""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class LogEntry:
    """Structured log entry with metadata."""
    timestamp: str
    level: LogLevel
    event: str
    message: str
    payload: Dict[str, Any] = field(default_factory=dict)
    session_id: Optional[str] = None
    user_id: Optional[str] = None
    correlation_id: Optional[str] = None


@dataclass
class LogMetrics:
    """Logging metrics and statistics."""
    total_entries: int = 0
    entries_by_level: Dict[str, int] = field(default_factory=dict)
    entries_by_event: Dict[str, int] = field(default_factory=dict)
    error_count: int = 0
    warning_count: int = 0
    last_entry_time: Optional[str] = None
    first_entry_time: Optional[str] = None
    log_file_size_bytes: int = 0
    rotation_count: int = 0


class LogRotator:
    """Log rotation handler with size-based rotation."""
    
    def __init__(self, max_size_mb: float = 10.0, max_files: int = 5):
        self.max_size_bytes = int(max_size_mb * 1024 * 1024)
        self.max_files = max_files
        self.log_dir = Path(__file__).resolve().parents[1] / "run_artifacts" / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
    
    def should_rotate(self, log_file: Path) -> bool:
        """Check if log file should be rotated."""
        if not log_file.exists():
            return False
        return log_file.stat().st_size >= self.max_size_bytes
    
    def rotate_log(self, log_file: Path) -> Path:
        """Rotate log file and return new log file path."""
        if not log_file.exists():
            return log_file
        
        # Create rotated filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        rotated_name = f"{log_file.stem}_{timestamp}{log_file.suffix}"
        rotated_path = log_file.parent / rotated_name
        
        # Move current log to rotated name
        log_file.rename(rotated_path)
        
        # Clean up old rotated files
        self._cleanup_old_logs()
        
        return log_file
    
    def _cleanup_old_logs(self) -> None:
        """Remove old rotated log files beyond max_files limit."""
        log_files = sorted(
            [f for f in self.log_dir.glob("run_*.jsonl") if f.name != "run.jsonl"],
            key=lambda f: f.stat().st_mtime,
            reverse=True
        )
        
        # Remove files beyond max_files limit
        for old_file in log_files[self.max_files:]:
            old_file.unlink()


class StructuredLogger:
    """Enhanced structured logger with metrics and rotation."""
    
    def __init__(
        self,
        log_file: Optional[Path] = None,
        max_size_mb: float = 10.0,
        max_files: int = 5,
        session_id: Optional[str] = None,
        user_id: Optional[str] = None
    ):
        self.log_dir = Path(__file__).resolve().parents[1] / "run_artifacts" / "logs"
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        self.log_file = log_file or (self.log_dir / "run.jsonl")
        self.rotator = LogRotator(max_size_mb, max_files)
        self.session_id = session_id
        self.user_id = user_id
        self.metrics = LogMetrics()
        
        # Initialize metrics
        self._update_metrics()
    
    def _update_metrics(self) -> None:
        """Update logging metrics from current log file."""
        if not self.log_file.exists():
            return
        
        self.metrics.log_file_size_bytes = self.log_file.stat().st_size
        
        # Read and analyze log entries
        entries = self._read_log_entries()
        self.metrics.total_entries = len(entries)
        
        if entries:
            self.metrics.first_entry_time = entries[0]["timestamp"]
            self.metrics.last_entry_time = entries[-1]["timestamp"]
            
            # Count by level and event
            for entry in entries:
                level = entry.get("level", "INFO")
                event = entry.get("event", "unknown")
                
                self.metrics.entries_by_level[level] = self.metrics.entries_by_level.get(level, 0) + 1
                self.metrics.entries_by_event[event] = self.metrics.entries_by_event.get(event, 0) + 1
                
                if level == "ERROR":
                    self.metrics.error_count += 1
                elif level == "WARNING":
                    self.metrics.warning_count += 1
    
    def _read_log_entries(self) -> List[Dict[str, Any]]:
        """Read log entries from file."""
        if not self.log_file.exists():
            return []
        
        entries = []
        try:
            with self.log_file.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        entries.append(json.loads(line))
        except (json.JSONDecodeError, IOError):
            pass
        
        return entries
    
    def _check_rotation(self) -> None:
        """Check if log rotation is needed."""
        if self.rotator.should_rotate(self.log_file):
            self.log_file = self.rotator.rotate_log(self.log_file)
            self.metrics.rotation_count += 1
            self._log_rotation_event()
    
    def _log_rotation_event(self) -> None:
        """Log rotation event."""
        basic_log_event("log_rotation", {
            "rotated_file": str(self.log_file),
            "rotation_count": self.metrics.rotation_count,
            "max_size_mb": self.rotator.max_size_bytes / (1024 * 1024)
        })
    
    def log(
        self,
        level: LogLevel,
        event: str,
        message: str,
        payload: Optional[Dict[str, Any]] = None,
        correlation_id: Optional[str] = None
    ) -> None:
        """Log a structured entry with rotation support."""
        self._check_rotation()
        
        entry = LogEntry(
            timestamp=datetime.now(timezone.utc).isoformat(),
            level=level,
            event=event,
            message=message,
            payload=payload or {},
            session_id=self.session_id,
            user_id=self.user_id,
            correlation_id=correlation_id
        )
        
        # Write to log file
        with self.log_file.open("a", encoding="utf-8") as f:
            f.write(json.dumps({
                "timestamp": entry.timestamp,
                "level": entry.level.value,
                "event": entry.event,
                "message": entry.message,
                "payload": entry.payload,
                "session_id": entry.session_id,
                "user_id": entry.user_id,
                "correlation_id": entry.correlation_id
            }, ensure_ascii=False) + "\n")
        
        # Update metrics
        self.metrics.total_entries += 1
        self.metrics.entries_by_level[level.value] = self.metrics.entries_by_level.get(level.value, 0) + 1
        self.metrics.entries_by_event[event] = self.metrics.entries_by_event.get(event, 0) + 1
        self.metrics.last_entry_time = entry.timestamp
        
        if level == LogLevel.ERROR:
            self.metrics.error_count += 1
        elif level == LogLevel.WARNING:
            self.metrics.warning_count += 1
        
        if not self.metrics.first_entry_time:
            self.metrics.first_entry_time = entry.timestamp
    
    def debug(self, event: str, message: str, payload: Optional[Dict[str, Any]] = None, correlation_id: Optional[str] = None) -> None:
        """Log debug level message."""
        self.log(LogLevel.DEBUG, event, message, payload, correlation_id)
    
    def info(self, event: str, message: str, payload: Optional[Dict[str, Any]] = None, correlation_id: Optional[str] = None) -> None:
        """Log info level message."""
        self.log(LogLevel.INFO, event, message, payload, correlation_id)
    
    def warning(self, event: str, message: str, payload: Optional[Dict[str, Any]] = None, correlation_id: Optional[str] = None) -> None:
        """Log warning level message."""
        self.log(LogLevel.WARNING, event, message, payload, correlation_id)
    
    def error(self, event: str, message: str, payload: Optional[Dict[str, Any]] = None, correlation_id: Optional[str] = None) -> None:
        """Log error level message."""
        self.log(LogLevel.ERROR, event, message, payload, correlation_id)
    
    def critical(self, event: str, message: str, payload: Optional[Dict[str, Any]] = None, correlation_id: Optional[str] = None) -> None:
        """Log critical level message."""
        self.log(LogLevel.CRITICAL, event, message, payload, correlation_id)
    
    def get_metrics(self) -> LogMetrics:
        """Get current logging metrics."""
        self._update_metrics()
        return self.metrics
    
    def get_log_entries(
        self,
        level: Optional[LogLevel] = None,
        event: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get log entries with optional filtering."""
        entries = self._read_log_entries()
        
        if level:
            entries = [e for e in entries if e.get("level") == level.value]
        
        if event:
            entries = [e for e in entries if e.get("event") == event]
        
        if limit:
            entries = entries[-limit:]
        
        return entries
    
    def export_metrics(self, output_path: Path) -> None:
        """Export metrics to JSON file."""
        metrics_data = {
            "total_entries": self.metrics.total_entries,
            "entries_by_level": self.metrics.entries_by_level,
            "entries_by_event": self.metrics.entries_by_event,
            "error_count": self.metrics.error_count,
            "warning_count": self.metrics.warning_count,
            "last_entry_time": self.metrics.last_entry_time,
            "first_entry_time": self.metrics.first_entry_time,
            "log_file_size_bytes": self.metrics.log_file_size_bytes,
            "rotation_count": self.metrics.rotation_count,
            "export_timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        output_path.write_text(json.dumps(metrics_data, indent=2), encoding="utf-8")


# Global logger instance
_global_logger: Optional[StructuredLogger] = None


def get_logger(
    session_id: Optional[str] = None,
    user_id: Optional[str] = None,
    max_size_mb: float = 10.0,
    max_files: int = 5
) -> StructuredLogger:
    """Get or create global logger instance."""
    global _global_logger
    
    if _global_logger is None:
        _global_logger = StructuredLogger(
            session_id=session_id,
            user_id=user_id,
            max_size_mb=max_size_mb,
            max_files=max_files
        )
    
    return _global_logger


def reset_global_logger() -> None:
    """Reset global logger instance (for testing)."""
    global _global_logger
    _global_logger = None


def log_structured(
    level: LogLevel,
    event: str,
    message: str,
    payload: Optional[Dict[str, Any]] = None,
    correlation_id: Optional[str] = None
) -> None:
    """Log structured entry using global logger."""
    logger = get_logger()
    logger.log(level, event, message, payload, correlation_id)


def get_log_metrics() -> LogMetrics:
    """Get current logging metrics."""
    logger = get_logger()
    return logger.get_metrics()


def export_log_metrics(output_path: Path) -> None:
    """Export logging metrics to file."""
    logger = get_logger()
    logger.export_metrics(output_path)


def cleanup_old_logs(max_age_days: int = 30) -> int:
    """Clean up log files older than specified days."""
    log_dir = Path(__file__).resolve().parents[1] / "run_artifacts" / "logs"
    if not log_dir.exists():
        return 0
    
    cutoff_time = time.time() - (max_age_days * 24 * 60 * 60)
    removed_count = 0
    
    for log_file in log_dir.glob("*.jsonl"):
        if log_file.name != "run.jsonl" and log_file.stat().st_mtime < cutoff_time:
            log_file.unlink()
            removed_count += 1
    
    return removed_count
