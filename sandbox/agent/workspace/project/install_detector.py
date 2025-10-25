"""Detection utilities for existing project installations."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Tuple

MANIFEST_NAME = "install_manifest.json"


def get_manifest_path(target: Path) -> Path:
    return target / MANIFEST_NAME


def detect_existing_install(target: Path) -> Tuple[bool, str]:
    """Return whether an installation exists and diagnostic message."""
    manifest = get_manifest_path(target)
    if not manifest.exists():
        return False, "Manifest not found."

    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return False, "Manifest is corrupted."

    required_keys = {"created_at", "version", "components"}
    if not required_keys.issubset(data.keys()):
        return False, "Manifest missing required keys."

    components = data.get("components") or {}
    missing_paths = [
        name for name, rel_path in components.items() if not (target / rel_path).exists()
    ]
    if missing_paths:
        return False, f"Manifest references missing components: {', '.join(missing_paths)}."

    return True, f"Installation detected (version {data['version']})."
