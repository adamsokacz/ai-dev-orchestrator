"""Windows installer automation for the video-to-PLY processing pipeline."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
import platform

if platform.system() == "Windows":
    import winreg
else:
    # Create dummy winreg for non-Windows systems
    class winreg:  # type: ignore[misc]
        HKEY_LOCAL_MACHINE = None
        HKEY_CURRENT_USER = None
        KEY_READ = None
        REG_SZ = None
        
        @staticmethod
        def OpenKey(*args, **kwargs):  # type: ignore[misc]
            return None
        
        @staticmethod
        def QueryValueEx(*args, **kwargs):  # type: ignore[misc]
            return ("", 0)
        
        @staticmethod
        def CloseKey(*args, **kwargs):  # type: ignore[misc]
            pass

from .logging_util import log_event


class InstallerType(Enum):
    """Types of installers."""
    CHOCOLATEY = "chocolatey"
    WINGET = "winget"
    MANUAL = "manual"
    PORTABLE = "portable"


class InstallStatus(Enum):
    """Installation status."""
    NOT_INSTALLED = "not_installed"
    INSTALLING = "installing"
    INSTALLED = "installed"
    FAILED = "failed"
    OUTDATED = "outdated"


@dataclass
class ToolInfo:
    """Information about a tool to install."""
    name: str
    display_name: str
    version: str
    installer_type: InstallerType
    download_url: Optional[str] = None
    checksum: Optional[str] = None
    install_args: List[str] = field(default_factory=list)
    silent_args: List[str] = field(default_factory=list)
    registry_path: Optional[str] = None
    executable_name: Optional[str] = None
    min_version: Optional[str] = None


@dataclass
class InstallResult:
    """Result of an installation operation."""
    tool_name: str
    success: bool
    status: InstallStatus
    message: str
    version: Optional[str] = None
    install_path: Optional[Path] = None
    error_details: Optional[str] = None


@dataclass
class WindowsInstallerConfig:
    """Configuration for Windows installer."""
    install_dir: Path
    temp_dir: Path
    use_admin: bool = False
    fallback_to_user: bool = True
    verify_checksums: bool = True
    timeout_seconds: int = 300
    retry_count: int = 3


class WindowsInstaller:
    """Windows installer automation system."""
    
    def __init__(self, config: WindowsInstallerConfig):
        self.config = config
        self.tools: Dict[str, ToolInfo] = {}
        self.install_results: Dict[str, InstallResult] = {}
        self._setup_tools()
    
    def _setup_tools(self) -> None:
        """Setup tool definitions."""
        self.tools = {
            "python": ToolInfo(
                name="python",
                display_name="Python",
                version="3.11.0",
                installer_type=InstallerType.CHOCOLATEY,
                install_args=["python", "--version=3.11.0"],
                silent_args=["--yes"],
                executable_name="python.exe",
                min_version="3.8.0"
            ),
            "ffmpeg": ToolInfo(
                name="ffmpeg",
                display_name="FFmpeg",
                version="6.0.0",
                installer_type=InstallerType.CHOCOLATEY,
                install_args=["ffmpeg"],
                silent_args=["--yes"],
                executable_name="ffmpeg.exe"
            ),
            "colmap": ToolInfo(
                name="colmap",
                display_name="COLMAP",
                version="3.8.0",
                installer_type=InstallerType.MANUAL,
                download_url="https://github.com/colmap/colmap/releases/download/3.8/COLMAP-3.8-windows.zip",
                executable_name="colmap.exe"
            ),
            "git": ToolInfo(
                name="git",
                display_name="Git",
                version="2.40.0",
                installer_type=InstallerType.CHOCOLATEY,
                install_args=["git"],
                silent_args=["--yes"],
                executable_name="git.exe"
            ),
            "vcpkg": ToolInfo(
                name="vcpkg",
                display_name="vcpkg",
                version="2023.04.15",
                installer_type=InstallerType.MANUAL,
                download_url="https://github.com/Microsoft/vcpkg/archive/refs/heads/master.zip",
                executable_name="vcpkg.exe"
            )
        }
    
    def _is_windows(self) -> bool:
        """Check if running on Windows."""
        return platform.system().lower() == "windows"
    
    def _has_admin_privileges(self) -> bool:
        """Check if running with administrator privileges."""
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            return False
    
    def _get_user_install_path(self, tool_name: str) -> Path:
        """Get user-specific install path."""
        user_profile = os.environ.get("USERPROFILE", "")
        if not user_profile:
            user_profile = os.path.expanduser("~")
        
        return Path(user_profile) / "AppData" / "Local" / "Programs" / tool_name
    
    def _get_system_install_path(self, tool_name: str) -> Path:
        """Get system-wide install path."""
        program_files = os.environ.get("PROGRAMFILES", "C:\\Program Files")
        return Path(program_files) / tool_name
    
    def _find_executable(self, tool_name: str, executable_name: str) -> Optional[Path]:
        """Find executable in system PATH or common locations."""
        # Check PATH first
        import shutil
        exe_path = shutil.which(executable_name)
        if exe_path:
            return Path(exe_path)
        
        # Check common installation directories
        tool_info = self.tools.get(tool_name)
        if not tool_info:
            return None
        
        search_paths = [
            self._get_user_install_path(tool_name),
            self._get_system_install_path(tool_name),
            Path("C:\\Program Files") / tool_name,
            Path("C:\\Program Files (x86)") / tool_name,
            Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / tool_name
        ]
        
        for search_path in search_paths:
            exe_path = search_path / executable_name
            if exe_path.exists():
                return exe_path
        
        return None
    
    def _get_installed_version(self, tool_name: str) -> Optional[str]:
        """Get installed version of a tool."""
        tool_info = self.tools.get(tool_name)
        if not tool_info:
            return None
        
        executable_path = self._find_executable(tool_name, tool_info.executable_name)
        if not executable_path:
            return None
        
        try:
            if tool_name == "python":
                result = subprocess.run(
                    [str(executable_path), "--version"],
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if result.returncode == 0:
                    version_line = result.stdout.strip()
                    # Extract version from "Python 3.11.0"
                    if "Python" in version_line:
                        return version_line.split()[1]
            
            elif tool_name == "ffmpeg":
                result = subprocess.run(
                    [str(executable_path), "-version"],
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if result.returncode == 0:
                    version_line = result.stdout.split('\n')[0]
                    # Extract version from "ffmpeg version 6.0.0"
                    if "version" in version_line:
                        return version_line.split()[2]
            
            elif tool_name == "git":
                result = subprocess.run(
                    [str(executable_path), "--version"],
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if result.returncode == 0:
                    version_line = result.stdout.strip()
                    # Extract version from "git version 2.40.0"
                    if "version" in version_line:
                        return version_line.split()[2]
            
            elif tool_name == "colmap":
                result = subprocess.run(
                    [str(executable_path), "--help"],
                    capture_output=True,
                    text=True,
                    timeout=30
                )
                if result.returncode == 0:
                    # COLMAP doesn't have a standard version flag, assume it's working
                    return "unknown"
            
        except Exception as e:
            log_event("version_check_failed", {
                "tool_name": tool_name,
                "error": str(e)
            })
        
        return None
    
    def _download_file(self, url: str, destination: Path, expected_checksum: Optional[str] = None) -> bool:
        """Download a file with optional checksum verification."""
        try:
            log_event("download_started", {
                "url": url,
                "destination": str(destination)
            })
            
            with urllib.request.urlopen(url, timeout=60) as response:
                with destination.open('wb') as f:
                    shutil.copyfileobj(response, f)
            
            # Verify checksum if provided
            if expected_checksum and self.config.verify_checksums:
                with destination.open('rb') as f:
                    file_hash = hashlib.sha256(f.read()).hexdigest()
                
                if file_hash != expected_checksum:
                    log_event("checksum_mismatch", {
                        "expected": expected_checksum,
                        "actual": file_hash
                    })
                    return False
            
            log_event("download_completed", {
                "url": url,
                "destination": str(destination),
                "size": destination.stat().st_size
            })
            
            return True
            
        except Exception as e:
            log_event("download_failed", {
                "url": url,
                "error": str(e)
            })
            return False
    
    def _extract_archive(self, archive_path: Path, extract_to: Path) -> bool:
        """Extract archive to destination."""
        try:
            log_event("extraction_started", {
                "archive": str(archive_path),
                "destination": str(extract_to)
            })
            
            extract_to.mkdir(parents=True, exist_ok=True)
            
            if archive_path.suffix.lower() == '.zip':
                with zipfile.ZipFile(archive_path, 'r') as zip_ref:
                    zip_ref.extractall(extract_to)
            else:
                log_event("unsupported_archive", {
                    "archive": str(archive_path)
                })
                return False
            
            log_event("extraction_completed", {
                "archive": str(archive_path),
                "destination": str(extract_to)
            })
            
            return True
            
        except Exception as e:
            log_event("extraction_failed", {
                "archive": str(archive_path),
                "error": str(e)
            })
            return False
    
    def _install_with_chocolatey(self, tool_info: ToolInfo) -> InstallResult:
        """Install tool using Chocolatey."""
        try:
            # Check if Chocolatey is available
            choco_path = shutil.which("choco")
            if not choco_path:
                return InstallResult(
                    tool_name=tool_info.name,
                    success=False,
                    status=InstallStatus.FAILED,
                    message="Chocolatey not found. Please install Chocolatey first.",
                    error_details="choco command not found in PATH"
                )
            
            # Build install command
            cmd = [choco_path, "install"] + tool_info.install_args + tool_info.silent_args
            
            log_event("chocolatey_install_started", {
                "tool": tool_info.name,
                "command": " ".join(cmd)
            })
            
            # Run installation
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=self.config.timeout_seconds
            )
            
            if result.returncode == 0:
                # Verify installation
                installed_version = self._get_installed_version(tool_info.name)
                if installed_version:
                    return InstallResult(
                        tool_name=tool_info.name,
                        success=True,
                        status=InstallStatus.INSTALLED,
                        message=f"Successfully installed {tool_info.display_name}",
                        version=installed_version
                    )
                else:
                    return InstallResult(
                        tool_name=tool_info.name,
                        success=False,
                        status=InstallStatus.FAILED,
                        message="Installation completed but tool not found",
                        error_details="Tool not found after installation"
                    )
            else:
                return InstallResult(
                    tool_name=tool_info.name,
                    success=False,
                    status=InstallStatus.FAILED,
                    message=f"Chocolatey installation failed: {result.stderr}",
                    error_details=result.stderr
                )
                
        except subprocess.TimeoutExpired:
            return InstallResult(
                tool_name=tool_info.name,
                success=False,
                status=InstallStatus.FAILED,
                message="Installation timed out",
                error_details="Timeout exceeded"
            )
        except Exception as e:
            return InstallResult(
                tool_name=tool_info.name,
                success=False,
                status=InstallStatus.FAILED,
                message=f"Installation failed: {str(e)}",
                error_details=str(e)
            )
    
    def _install_manual(self, tool_info: ToolInfo) -> InstallResult:
        """Install tool manually by downloading and extracting."""
        try:
            if not tool_info.download_url:
                return InstallResult(
                    tool_name=tool_info.name,
                    success=False,
                    status=InstallStatus.FAILED,
                    message="No download URL provided",
                    error_details="download_url is None"
                )
            
            # Create temp directory
            temp_dir = self.config.temp_dir / tool_info.name
            temp_dir.mkdir(parents=True, exist_ok=True)
            
            # Download archive
            archive_name = Path(tool_info.download_url).name
            archive_path = temp_dir / archive_name
            
            if not self._download_file(tool_info.download_url, archive_path, tool_info.checksum):
                return InstallResult(
                    tool_name=tool_info.name,
                    success=False,
                    status=InstallStatus.FAILED,
                    message="Download failed",
                    error_details="Download or checksum verification failed"
                )
            
            # Determine install path
            if self.config.use_admin and self._has_admin_privileges():
                install_path = self._get_system_install_path(tool_info.name)
            else:
                install_path = self._get_user_install_path(tool_info.name)
            
            # Extract archive
            if not self._extract_archive(archive_path, install_path):
                return InstallResult(
                    tool_name=tool_info.name,
                    success=False,
                    status=InstallStatus.FAILED,
                    message="Extraction failed",
                    error_details="Failed to extract archive"
                )
            
            # Find executable
            executable_path = self._find_executable(tool_info.name, tool_info.executable_name)
            if not executable_path:
                return InstallResult(
                    tool_name=tool_info.name,
                    success=False,
                    status=InstallStatus.FAILED,
                    message="Executable not found after installation",
                    error_details="Executable not found in extracted files"
                )
            
            # Verify installation
            installed_version = self._get_installed_version(tool_info.name)
            
            return InstallResult(
                tool_name=tool_info.name,
                success=True,
                status=InstallStatus.INSTALLED,
                message=f"Successfully installed {tool_info.display_name}",
                version=installed_version,
                install_path=executable_path
            )
            
        except Exception as e:
            return InstallResult(
                tool_name=tool_info.name,
                success=False,
                status=InstallStatus.FAILED,
                message=f"Manual installation failed: {str(e)}",
                error_details=str(e)
            )
    
    def install_tool(self, tool_name: str) -> InstallResult:
        """Install a specific tool."""
        if not self._is_windows():
            return InstallResult(
                tool_name=tool_name,
                success=False,
                status=InstallStatus.FAILED,
                message="Windows installer only works on Windows",
                error_details="Not running on Windows"
            )
        
        tool_info = self.tools.get(tool_name)
        if not tool_info:
            return InstallResult(
                tool_name=tool_name,
                success=False,
                status=InstallStatus.FAILED,
                message=f"Unknown tool: {tool_name}",
                error_details="Tool not found in configuration"
            )
        
        # Check if already installed
        installed_version = self._get_installed_version(tool_name)
        if installed_version:
            return InstallResult(
                tool_name=tool_name,
                success=True,
                status=InstallStatus.INSTALLED,
                message=f"{tool_info.display_name} is already installed",
                version=installed_version
            )
        
        log_event("tool_install_started", {
            "tool": tool_name,
            "installer_type": tool_info.installer_type.value
        })
        
        # Install based on type
        if tool_info.installer_type == InstallerType.CHOCOLATEY:
            result = self._install_with_chocolatey(tool_info)
        elif tool_info.installer_type == InstallerType.MANUAL:
            result = self._install_manual(tool_info)
        else:
            result = InstallResult(
                tool_name=tool_name,
                success=False,
                status=InstallStatus.FAILED,
                message=f"Unsupported installer type: {tool_info.installer_type}",
                error_details="Installer type not implemented"
            )
        
        self.install_results[tool_name] = result
        
        log_event("tool_install_completed", {
            "tool": tool_name,
            "success": result.success,
            "status": result.status.value
        })
        
        return result
    
    def install_all_tools(self) -> Dict[str, InstallResult]:
        """Install all configured tools."""
        results = {}
        
        for tool_name in self.tools:
            result = self.install_tool(tool_name)
            results[tool_name] = result
        
        return results
    
    def check_tool_status(self, tool_name: str) -> InstallStatus:
        """Check installation status of a tool."""
        tool_info = self.tools.get(tool_name)
        if not tool_info:
            return InstallStatus.NOT_INSTALLED
        
        executable_path = self._find_executable(tool_name, tool_info.executable_name)
        if not executable_path:
            return InstallStatus.NOT_INSTALLED
        
        installed_version = self._get_installed_version(tool_name)
        if not installed_version:
            return InstallStatus.NOT_INSTALLED
        
        # Check if version meets minimum requirements
        if tool_info.min_version:
            try:
                from packaging import version
                if version.parse(installed_version) < version.parse(tool_info.min_version):
                    return InstallStatus.OUTDATED
            except Exception:
                # If version comparison fails, assume it's okay
                pass
        
        return InstallStatus.INSTALLED
    
    def get_installation_summary(self) -> Dict[str, Any]:
        """Get summary of all installations."""
        summary = {
            "total_tools": len(self.tools),
            "installed_tools": 0,
            "failed_tools": 0,
            "not_installed_tools": 0,
            "outdated_tools": 0,
            "tools": {}
        }
        
        for tool_name in self.tools:
            status = self.check_tool_status(tool_name)
            tool_info = self.tools[tool_name]
            
            tool_summary = {
                "name": tool_info.display_name,
                "status": status.value,
                "version": self._get_installed_version(tool_name),
                "executable_path": str(self._find_executable(tool_name, tool_info.executable_name)) if self._find_executable(tool_name, tool_info.executable_name) else None
            }
            
            summary["tools"][tool_name] = tool_summary
            
            if status == InstallStatus.INSTALLED:
                summary["installed_tools"] += 1
            elif status == InstallStatus.FAILED:
                summary["failed_tools"] += 1
            elif status == InstallStatus.NOT_INSTALLED:
                summary["not_installed_tools"] += 1
            elif status == InstallStatus.OUTDATED:
                summary["outdated_tools"] += 1
        
        return summary


def create_windows_installer(
    install_dir: Optional[Path] = None,
    temp_dir: Optional[Path] = None,
    use_admin: bool = False,
    fallback_to_user: bool = True
) -> WindowsInstaller:
    """Create a Windows installer instance."""
    if install_dir is None:
        install_dir = Path("C:\\Program Files\\VideoToPLY")
    
    if temp_dir is None:
        temp_dir = Path(tempfile.gettempdir()) / "VideoToPLY_Installer"
    
    config = WindowsInstallerConfig(
        install_dir=install_dir,
        temp_dir=temp_dir,
        use_admin=use_admin,
        fallback_to_user=fallback_to_user
    )
    
    return WindowsInstaller(config)


def install_toolchain_windows(
    tools: Optional[List[str]] = None,
    use_admin: bool = False,
    fallback_to_user: bool = True
) -> Dict[str, InstallResult]:
    """Install Windows toolchain."""
    installer = create_windows_installer(
        use_admin=use_admin,
        fallback_to_user=fallback_to_user
    )
    
    if tools:
        results = {}
        for tool in tools:
            results[tool] = installer.install_tool(tool)
        return results
    else:
        return installer.install_all_tools()


def check_windows_toolchain_status() -> Dict[str, Any]:
    """Check status of Windows toolchain."""
    installer = create_windows_installer()
    return installer.get_installation_summary()
