"""Utilities for structured logging into the run_artifacts directory."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

WORKSPACE_DIR = Path(__file__).resolve().parents[1]
RUN_DIR = WORKSPACE_DIR / "run_artifacts"
LOG_DIR = RUN_DIR / "logs"
LOG_FILE = LOG_DIR / "run.jsonl"


def _ensure_directories() -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def log_event(event: str, payload: Dict[str, Any]) -> None:
    """Append a JSON log entry with an ISO 8601 timestamp."""
    _ensure_directories()
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "payload": payload,
    }
    with LOG_FILE.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_logs() -> list[Dict[str, Any]]:
    """Load log entries for inspection/testing."""
    if not LOG_FILE.exists():
        return []
    with LOG_FILE.open("r", encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]
