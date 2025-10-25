"""Dependency detection utilities."""

from __future__ import annotations

import json
import os
import platform
import shutil
from pathlib import Path
from typing import Dict, Iterable, Mapping, Sequence

from .logging_util import log_event, RUN_DIR

KNOWN_DEPENDENCIES: Sequence[str] = ("python", "pip", "git", "ffmpeg")
REPORT_PATH = RUN_DIR / "reports" / "dependency_report.json"


def _split_path(path_value: str) -> Iterable[str]:
    return [entry for entry in path_value.split(os.pathsep) if entry]


def _unique_existing_paths(paths: Iterable[str]) -> list[str]:
    seen = set()
    valid = []
    for entry in paths:
        normalized = str(Path(entry).expanduser().resolve())
        if normalized not in seen and Path(normalized).exists():
            seen.add(normalized)
            valid.append(normalized)
    return sorted(valid)


def _collect_common_locations(env: Mapping[str, str]) -> list[str]:
    candidates = set()
    system = platform.system().lower()

    if system == "windows":
        for key in ("ProgramFiles", "ProgramFiles(x86)", "ProgramData", "LocalAppData"):
            value = env.get(key)
            if value:
                candidates.add(str(Path(value).expanduser().resolve()))
        candidates.add(str(Path("C:/Program Files").resolve()))
        candidates.add(str(Path("C:/Program Files (x86)").resolve()))
    else:
        for value in ("/usr/local/bin", "/usr/bin", "/opt", "/Applications"):
            candidates.add(str(Path(value).resolve()))

    existing = [path for path in candidates if Path(path).exists()]
    return sorted(existing)


def _detect_executable(name: str, env: Mapping[str, str]) -> Dict[str, object]:
    path = shutil.which(name, path=env.get("PATH"))
    record: Dict[str, object] = {"name": name, "found": bool(path)}
    if path:
        record["path"] = str(Path(path).resolve())
    return record


def generate_report(env: Mapping[str, str] | None = None) -> Dict[str, object]:
    env = env or os.environ

    path_entries = _unique_existing_paths(_split_path(env.get("PATH", "")))
    common_locations = _collect_common_locations(env)
    dependencies = sorted(
        (_detect_executable(name, env) for name in KNOWN_DEPENDENCIES),
        key=lambda item: item["name"],
    )

    report = {
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
        },
        "path_entries": path_entries,
        "common_locations": common_locations,
        "dependencies": dependencies,
    }
    return report


def write_report(report: Mapping[str, object], output_path: Path | None = None) -> Path:
    output_path = output_path or REPORT_PATH
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False),
        encoding="utf-8",
    )
    log_event("dependency_report_written", {"path": str(output_path)})
    return output_path


def run_dependency_scan(
    env: Mapping[str, str] | None = None,
    *,
    output_path: Path | None = None,
) -> Dict[str, object]:
    report = generate_report(env=env)
    write_report(report, output_path=output_path)
    return report
