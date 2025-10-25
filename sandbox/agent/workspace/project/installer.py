"""Windows installer workflow simulation with logging and fallbacks."""

from __future__ import annotations

import hashlib
import os
import platform
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping, Optional, Tuple

from .logging_util import RUN_DIR, log_event

MANIFEST_NAME = "toolchain_manifest.json"


class InstallationError(RuntimeError):
    """Raised when the installer cannot complete."""


@dataclass
class InstallResult:
    target: Path
    used_fallback: bool
    package_hash: str
    message: str
    success: bool = True


def _default_paths(env: Mapping[str, str]) -> Tuple[Path, Path]:
    system = platform.system().lower()
    if system == "windows":
        program_files = env.get("ProgramFiles") or "C:/Program Files"
        prefer = Path(program_files) / "VideoToPlyToolchain"
        local = env.get("LOCALAPPDATA") or (Path.home() / "AppData" / "Local")
        fallback = Path(local) / "VideoToPlyToolchain"
    else:
        prefer = Path.home() / ".cache" / "video_to_ply_toolchain"
        fallback = Path.home() / ".local" / "video_to_ply_toolchain"
    return prefer, fallback


def _hash_file(source: Path) -> str:
    sha = hashlib.sha256()
    with source.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8192), b""):
            sha.update(chunk)
    return sha.hexdigest()


def _ensure_target_dir(path: Path, *, force: bool) -> bool:
    if path.exists():
        if not force:
            return False
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)
    return True


def _write_manifest(target: Path, *, package_hash: str) -> Path:
    manifest = target / MANIFEST_NAME
    manifest.write_text(
        f'{{"package_hash": "{package_hash}", "target": "{str(target)}"}}\n',
        encoding="utf-8",
    )
    return manifest


def install_toolchain(
    package_source: Path,
    *,
    preferred_path: Optional[Path] = None,
    fallback_path: Optional[Path] = None,
    force: bool = False,
    env: Mapping[str, str] | None = None,
) -> InstallResult:
    env = env or os.environ
    if not package_source.exists():
        log_event(
            "installation_failed",
            {
                "reason": "package_missing",
                "package": str(package_source),
            },
        )
        raise InstallationError(f"Package not found: {package_source}")

    default_prefer, default_fallback = _default_paths(env)
    prefer = (preferred_path or default_prefer).expanduser()
    fallback = (fallback_path or default_fallback).expanduser()
    package_hash = _hash_file(package_source)
    candidates = (
        (prefer, False),
        (fallback, True),
    )

    log_event(
        "installation_started",
        {
            "package": str(package_source),
            "preferred": str(prefer),
            "fallback": str(fallback),
            "force": force,
        },
    )

    last_error: Optional[Exception] = None
    for path, is_fallback in candidates:
        try:
            created = _ensure_target_dir(path, force=force)
            _write_manifest(path, package_hash=package_hash)
            log_event(
                "installation_completed",
                {
                    "target": str(path),
                    "used_fallback": is_fallback,
                    "package_hash": package_hash,
                    "created": created,
                },
            )
            return InstallResult(
                target=path.resolve(),
                used_fallback=is_fallback,
                package_hash=package_hash,
                message="Installation completed." if created else "Installation already present.",
                success=True,
            )
        except PermissionError as exc:
            last_error = exc
            log_event(
                "installation_permission_error",
                {"target": str(path), "used_fallback": is_fallback, "error": str(exc)},
            )
        except Exception as exc:
            log_event(
                "installation_failed",
                {"target": str(path), "used_fallback": is_fallback, "error": str(exc)},
            )
            raise InstallationError(f"Installation failed for {path}") from exc

    raise InstallationError(
        f"Unable to install package; attempted {prefer} and {fallback}"
    ) from last_error
