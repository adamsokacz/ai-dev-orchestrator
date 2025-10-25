"""High-level actions for initializing and verifying the program setup."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Optional

from .install_detector import detect_existing_install, get_manifest_path
from .logging_util import log_event

DEFAULT_COMPONENTS = {
    "config": "config/settings.json",
    "pipelines": "pipelines",
    "artifacts": "artifacts",
}


@dataclass
class SetupResult:
    target: Path
    created: bool
    message: str
    manifest_path: Path


def _write_manifest(target: Path, components: Dict[str, str]) -> Path:
    manifest_path = get_manifest_path(target)
    manifest_path.write_text(
        json.dumps(
            {
                "created_at": datetime.now(timezone.utc).isoformat(),
                "version": "1.0.0",
                "components": components,
            },
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return manifest_path


def _create_components(target: Path, components: Dict[str, str]) -> None:
    for name, rel_path in components.items():
        path = target / rel_path
        if name == "config":
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_text(
                    json.dumps(
                        {
                            "pipelines": [],
                            "paths": {
                                "workspace": str(target),
                                "artifacts": str((target / "artifacts").resolve()),
                            },
                        },
                        indent=2,
                        ensure_ascii=False,
                    ),
                    encoding="utf-8",
                )
        else:
            path.mkdir(parents=True, exist_ok=True)


def perform_program_setup(target: Path, *, force: bool = False) -> SetupResult:
    """Initialize the program structure in ``target``."""
    target = target.expanduser().resolve()
    target.mkdir(parents=True, exist_ok=True)

    exists, message = detect_existing_install(target)
    if exists and not force:
        log_event(
            "setup_skipped",
            {"target": str(target), "reason": "installation_exists", "details": message},
        )
        return SetupResult(target, created=False, message=message, manifest_path=get_manifest_path(target))

    components = DEFAULT_COMPONENTS.copy()
    _create_components(target, components)
    manifest_path = _write_manifest(target, components)
    log_event(
        "setup_completed",
        {"target": str(target), "manifest": str(manifest_path), "components": components},
    )
    return SetupResult(target, created=True, message="Setup completed.", manifest_path=manifest_path)


def summarize_status(target: Path) -> Dict[str, Optional[str]]:
    target = target.expanduser().resolve()
    exists, message = detect_existing_install(target)
    status = "ready" if exists else "missing"
    return {"target": str(target), "status": status, "message": message}
