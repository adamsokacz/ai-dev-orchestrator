"""Tests for Windows installer functionality."""

import hashlib
import json
import os
import platform
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.windows_installer import (  # noqa: E402
    InstallerType,
    InstallStatus,
    ToolInfo,
    InstallResult,
    WindowsInstallerConfig,
    WindowsInstaller,
    create_windows_installer,
    install_toolchain_windows,
    check_windows_toolchain_status,
)
from project.logging_util import read_logs  # noqa: E402


class TestWindowsInstaller(TestCase):
    """Test cases for Windows installer functionality."""
    
    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir) if self.tmp_dir.exists() else None)
    
    def test_installer_type_enum(self):
        """Test InstallerType enum values."""
        self.assertEqual(InstallerType.CHOCOLATEY.value, "chocolatey")
        self.assertEqual(InstallerType.WINGET.value, "winget")
        self.assertEqual(InstallerType.MANUAL.value, "manual")
        self.assertEqual(InstallerType.PORTABLE.value, "portable")
    
    def test_install_status_enum(self):
        """Test InstallStatus enum values."""
        self.assertEqual(InstallStatus.NOT_INSTALLED.value, "not_installed")
        self.assertEqual(InstallStatus.INSTALLING.value, "installing")
        self.assertEqual(InstallStatus.INSTALLED.value, "installed")
        self.assertEqual(InstallStatus.FAILED.value, "failed")
        self.assertEqual(InstallStatus.OUTDATED.value, "outdated")
    
    def test_tool_info_creation(self):
        """Test ToolInfo dataclass creation."""
        tool_info = ToolInfo(
            name="test_tool",
            display_name="Test Tool",
            version="1.0.0",
            installer_type=InstallerType.MANUAL,
            download_url="https://example.com/test.zip",
            checksum="abc123",
            install_args=["install"],
            silent_args=["--silent"],
            registry_path="HKEY_LOCAL_MACHINE\\SOFTWARE\\Test",
            executable_name="test.exe",
            min_version="1.0.0"
        )
        
        self.assertEqual(tool_info.name, "test_tool")
        self.assertEqual(tool_info.display_name, "Test Tool")
        self.assertEqual(tool_info.version, "1.0.0")
        self.assertEqual(tool_info.installer_type, InstallerType.MANUAL)
        self.assertEqual(tool_info.download_url, "https://example.com/test.zip")
        self.assertEqual(tool_info.checksum, "abc123")
        self.assertEqual(tool_info.install_args, ["install"])
        self.assertEqual(tool_info.silent_args, ["--silent"])
        self.assertEqual(tool_info.registry_path, "HKEY_LOCAL_MACHINE\\SOFTWARE\\Test")
        self.assertEqual(tool_info.executable_name, "test.exe")
        self.assertEqual(tool_info.min_version, "1.0.0")
    
    def test_install_result_creation(self):
        """Test InstallResult dataclass creation."""
        result = InstallResult(
            tool_name="test_tool",
            success=True,
            status=InstallStatus.INSTALLED,
            message="Installation successful",
            version="1.0.0",
            install_path=Path("C:\\Program Files\\test.exe"),
            error_details=None
        )
        
        self.assertEqual(result.tool_name, "test_tool")
        self.assertTrue(result.success)
        self.assertEqual(result.status, InstallStatus.INSTALLED)
        self.assertEqual(result.message, "Installation successful")
        self.assertEqual(result.version, "1.0.0")
        self.assertEqual(result.install_path, Path("C:\\Program Files\\test.exe"))
        self.assertIsNone(result.error_details)
    
    def test_windows_installer_config_creation(self):
        """Test WindowsInstallerConfig dataclass creation."""
        config = WindowsInstallerConfig(
            install_dir=Path("C:\\Program Files"),
            temp_dir=Path("C:\\Temp"),
            use_admin=True,
            fallback_to_user=False,
            verify_checksums=True,
            timeout_seconds=600,
            retry_count=5
        )
        
        self.assertEqual(config.install_dir, Path("C:\\Program Files"))
        self.assertEqual(config.temp_dir, Path("C:\\Temp"))
        self.assertTrue(config.use_admin)
        self.assertFalse(config.fallback_to_user)
        self.assertTrue(config.verify_checksums)
        self.assertEqual(config.timeout_seconds, 600)
        self.assertEqual(config.retry_count, 5)
    
    def test_windows_installer_creation(self):
        """Test WindowsInstaller creation."""
        config = WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        )
        
        installer = WindowsInstaller(config)
        
        self.assertEqual(installer.config, config)
        self.assertIsInstance(installer.tools, dict)
        self.assertIsInstance(installer.install_results, dict)
        self.assertIn("python", installer.tools)
        self.assertIn("ffmpeg", installer.tools)
        self.assertIn("colmap", installer.tools)
    
    def test_is_windows(self):
        """Test Windows detection."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock platform.system to return "Windows"
        with mock.patch('platform.system', return_value="Windows"):
            self.assertTrue(installer._is_windows())
        
        with mock.patch('platform.system', return_value="Linux"):
            self.assertFalse(installer._is_windows())
    
    def test_has_admin_privileges(self):
        """Test admin privileges detection."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock ctypes.windll.shell32.IsUserAnAdmin
        with mock.patch('ctypes.windll.shell32.IsUserAnAdmin', return_value=True):
            self.assertTrue(installer._has_admin_privileges())
        
        with mock.patch('ctypes.windll.shell32.IsUserAnAdmin', return_value=False):
            self.assertFalse(installer._has_admin_privileges())
    
    def test_get_user_install_path(self):
        """Test user install path generation."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        with mock.patch.dict(os.environ, {"USERPROFILE": "C:\\Users\\Test"}):
            path = installer._get_user_install_path("test_tool")
            expected = Path("C:\\Users\\Test\\AppData\\Local\\Programs\\test_tool")
            self.assertEqual(path, expected)
    
    def test_get_system_install_path(self):
        """Test system install path generation."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        with mock.patch.dict(os.environ, {"PROGRAMFILES": "C:\\Program Files"}):
            path = installer._get_system_install_path("test_tool")
            expected = Path("C:\\Program Files\\test_tool")
            self.assertEqual(path, expected)
    
    def test_find_executable(self):
        """Test executable finding."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Create a mock executable
        test_exe = self.tmp_dir / "test.exe"
        test_exe.write_text("mock executable")
        test_exe.chmod(0o755)
        
        # Mock shutil.which to return our test executable
        with mock.patch('shutil.which', return_value=str(test_exe)):
            result = installer._find_executable("test_tool", "test.exe")
            self.assertEqual(result, test_exe)
    
    def test_get_installed_version_python(self):
        """Test Python version detection."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock subprocess.run for Python version check
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = "Python 3.11.0\n"
            
            version = installer._get_installed_version("python")
            self.assertEqual(version, "3.11.0")
    
    def test_get_installed_version_ffmpeg(self):
        """Test FFmpeg version detection."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock subprocess.run for FFmpeg version check
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = "ffmpeg version 6.0.0 Copyright (c) 2000-2023\n"
            
            version = installer._get_installed_version("ffmpeg")
            self.assertEqual(version, "6.0.0")
    
    def test_get_installed_version_git(self):
        """Test Git version detection."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock subprocess.run for Git version check
        with mock.patch('subprocess.run') as mock_run:
            mock_run.return_value.returncode = 0
            mock_run.return_value.stdout = "git version 2.40.0.windows.1\n"
            
            version = installer._get_installed_version("git")
            self.assertEqual(version, "2.40.0.windows.1")
    
    def test_download_file(self):
        """Test file download functionality."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Create a mock file
        test_file = self.tmp_dir / "test.txt"
        test_file.write_text("test content")
        
        # Mock urllib.request.urlopen
        with mock.patch('urllib.request.urlopen') as mock_urlopen:
            mock_response = mock.MagicMock()
            mock_response.__enter__.return_value = test_file.open('rb')
            mock_urlopen.return_value = mock_response
            
            destination = self.tmp_dir / "downloaded.txt"
            result = installer._download_file("https://example.com/test.txt", destination)
            
            self.assertTrue(result)
            self.assertTrue(destination.exists())
    
    def test_download_file_with_checksum(self):
        """Test file download with checksum verification."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Create test content and calculate checksum
        test_content = b"test content"
        expected_checksum = hashlib.sha256(test_content).hexdigest()
        
        # Mock urllib.request.urlopen
        with mock.patch('urllib.request.urlopen') as mock_urlopen:
            mock_response = mock.MagicMock()
            mock_response.__enter__.return_value = mock.MagicMock()
            mock_response.__enter__.return_value.read.return_value = test_content
            mock_urlopen.return_value = mock_response
            
            destination = self.tmp_dir / "downloaded.txt"
            result = installer._download_file("https://example.com/test.txt", destination, expected_checksum)
            
            self.assertTrue(result)
            self.assertTrue(destination.exists())
    
    def test_extract_archive(self):
        """Test archive extraction."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Create a test zip file
        test_zip = self.tmp_dir / "test.zip"
        with zipfile.ZipFile(test_zip, 'w') as zipf:
            zipf.writestr("test.txt", "test content")
        
        # Extract to destination
        extract_to = self.tmp_dir / "extracted"
        result = installer._extract_archive(test_zip, extract_to)
        
        self.assertTrue(result)
        self.assertTrue(extract_to.exists())
        self.assertTrue((extract_to / "test.txt").exists())
    
    def test_install_with_chocolatey(self):
        """Test Chocolatey installation."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock shutil.which to return choco path
        with mock.patch('shutil.which', return_value="C:\\choco.exe"):
            # Mock subprocess.run for choco install
            with mock.patch('subprocess.run') as mock_run:
                mock_run.return_value.returncode = 0
                mock_run.return_value.stdout = "Installation successful"
                mock_run.return_value.stderr = ""
                
                # Mock version check
                with mock.patch.object(installer, '_get_installed_version', return_value="1.0.0"):
                    result = installer._install_with_chocolatey(installer.tools["python"])
                    
                    self.assertTrue(result.success)
                    self.assertEqual(result.status, InstallStatus.INSTALLED)
                    self.assertEqual(result.tool_name, "python")
    
    def test_install_with_chocolatey_failure(self):
        """Test Chocolatey installation failure."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock shutil.which to return None (choco not found)
        with mock.patch('shutil.which', return_value=None):
            result = installer._install_with_chocolatey(installer.tools["python"])
            
            self.assertFalse(result.success)
            self.assertEqual(result.status, InstallStatus.FAILED)
            self.assertIn("Chocolatey not found", result.message)
    
    def test_install_manual(self):
        """Test manual installation."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Create a test tool info
        tool_info = ToolInfo(
            name="test_tool",
            display_name="Test Tool",
            version="1.0.0",
            installer_type=InstallerType.MANUAL,
            download_url="https://example.com/test.zip",
            executable_name="test.exe"
        )
        
        # Mock download and extraction
        with mock.patch.object(installer, '_download_file', return_value=True):
            with mock.patch.object(installer, '_extract_archive', return_value=True):
                with mock.patch.object(installer, '_find_executable', return_value=Path("C:\\test.exe")):
                    with mock.patch.object(installer, '_get_installed_version', return_value="1.0.0"):
                        result = installer._install_manual(tool_info)
                        
                        self.assertTrue(result.success)
                        self.assertEqual(result.status, InstallStatus.INSTALLED)
                        self.assertEqual(result.tool_name, "test_tool")
    
    def test_install_tool_not_windows(self):
        """Test install tool on non-Windows system."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock _is_windows to return False
        with mock.patch.object(installer, '_is_windows', return_value=False):
            result = installer.install_tool("python")
            
            self.assertFalse(result.success)
            self.assertEqual(result.status, InstallStatus.FAILED)
            self.assertIn("Windows installer only works on Windows", result.message)
    
    def test_install_tool_unknown(self):
        """Test install unknown tool."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        result = installer.install_tool("unknown_tool")
        
        self.assertFalse(result.success)
        self.assertEqual(result.status, InstallStatus.FAILED)
        self.assertIn("Unknown tool", result.message)
    
    def test_install_tool_already_installed(self):
        """Test install tool that's already installed."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock version check to return a version
        with mock.patch.object(installer, '_get_installed_version', return_value="3.11.0"):
            result = installer.install_tool("python")
            
            self.assertTrue(result.success)
            self.assertEqual(result.status, InstallStatus.INSTALLED)
            self.assertIn("already installed", result.message)
    
    def test_check_tool_status(self):
        """Test tool status checking."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Test unknown tool
        status = installer.check_tool_status("unknown_tool")
        self.assertEqual(status, InstallStatus.NOT_INSTALLED)
        
        # Test tool not found
        with mock.patch.object(installer, '_find_executable', return_value=None):
            status = installer.check_tool_status("python")
            self.assertEqual(status, InstallStatus.NOT_INSTALLED)
        
        # Test tool found but no version
        with mock.patch.object(installer, '_find_executable', return_value=Path("C:\\python.exe")):
            with mock.patch.object(installer, '_get_installed_version', return_value=None):
                status = installer.check_tool_status("python")
                self.assertEqual(status, InstallStatus.NOT_INSTALLED)
        
        # Test tool installed
        with mock.patch.object(installer, '_find_executable', return_value=Path("C:\\python.exe")):
            with mock.patch.object(installer, '_get_installed_version', return_value="3.11.0"):
                status = installer.check_tool_status("python")
                self.assertEqual(status, InstallStatus.INSTALLED)
    
    def test_get_installation_summary(self):
        """Test installation summary generation."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock check_tool_status to return different statuses
        with mock.patch.object(installer, 'check_tool_status') as mock_check:
            mock_check.side_effect = [
                InstallStatus.INSTALLED,
                InstallStatus.NOT_INSTALLED,
                InstallStatus.FAILED,
                InstallStatus.OUTDATED,
                InstallStatus.INSTALLED
            ]
            
            summary = installer.get_installation_summary()
            
            self.assertEqual(summary["total_tools"], 5)
            self.assertEqual(summary["installed_tools"], 2)
            self.assertEqual(summary["not_installed_tools"], 1)
            self.assertEqual(summary["failed_tools"], 1)
            self.assertEqual(summary["outdated_tools"], 1)
            self.assertIn("tools", summary)
    
    def test_create_windows_installer(self):
        """Test Windows installer creation."""
        installer = create_windows_installer(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp",
            use_admin=True,
            fallback_to_user=False
        )
        
        self.assertIsInstance(installer, WindowsInstaller)
        self.assertEqual(installer.config.install_dir, self.tmp_dir / "install")
        self.assertEqual(installer.config.temp_dir, self.tmp_dir / "temp")
        self.assertTrue(installer.config.use_admin)
        self.assertFalse(installer.config.fallback_to_user)
    
    def test_install_toolchain_windows(self):
        """Test toolchain installation."""
        # Mock the installer
        with mock.patch('project.windows_installer.create_windows_installer') as mock_create:
            mock_installer = mock.MagicMock()
            mock_installer.install_tool.return_value = InstallResult(
                tool_name="python",
                success=True,
                status=InstallStatus.INSTALLED,
                message="Success"
            )
            mock_installer.install_all_tools.return_value = {
                "python": InstallResult(
                    tool_name="python",
                    success=True,
                    status=InstallStatus.INSTALLED,
                    message="Success"
                )
            }
            mock_create.return_value = mock_installer
            
            # Test with specific tools
            results = install_toolchain_windows(["python"], use_admin=True)
            self.assertIn("python", results)
            self.assertTrue(results["python"].success)
            
            # Test with all tools
            results = install_toolchain_windows(use_admin=True)
            self.assertIn("python", results)
    
    def test_check_windows_toolchain_status(self):
        """Test toolchain status checking."""
        # Mock the installer
        with mock.patch('project.windows_installer.create_windows_installer') as mock_create:
            mock_installer = mock.MagicMock()
            mock_installer.get_installation_summary.return_value = {
                "total_tools": 5,
                "installed_tools": 3,
                "failed_tools": 1,
                "not_installed_tools": 1,
                "outdated_tools": 0
            }
            mock_create.return_value = mock_installer
            
            summary = check_windows_toolchain_status()
            self.assertEqual(summary["total_tools"], 5)
            self.assertEqual(summary["installed_tools"], 3)
    
    def test_windows_installer_logging(self):
        """Test that Windows installer operations are properly logged."""
        installer = WindowsInstaller(WindowsInstallerConfig(
            install_dir=self.tmp_dir / "install",
            temp_dir=self.tmp_dir / "temp"
        ))
        
        # Mock Windows environment
        with mock.patch.object(installer, '_is_windows', return_value=True):
            # Mock admin privileges
            with mock.patch.object(installer, '_has_admin_privileges', return_value=True):
                # Mock tool installation
                with mock.patch.object(installer, '_get_installed_version', return_value=None):
                    with mock.patch.object(installer, '_install_with_chocolatey') as mock_install:
                        mock_install.return_value = InstallResult(
                            tool_name="python",
                            success=True,
                            status=InstallStatus.INSTALLED,
                            message="Success"
                        )
                        
                        installer.install_tool("python")
        
        # Check that logging occurred
        logs = read_logs()
        install_logs = [log for log in logs if log.get("event") == "tool_install_started"]
        self.assertTrue(len(install_logs) > 0)
    
    def test_tool_info_defaults(self):
        """Test ToolInfo with default values."""
        tool_info = ToolInfo(
            name="test_tool",
            display_name="Test Tool",
            version="1.0.0",
            installer_type=InstallerType.MANUAL
        )
        
        self.assertEqual(tool_info.name, "test_tool")
        self.assertEqual(tool_info.display_name, "Test Tool")
        self.assertEqual(tool_info.version, "1.0.0")
        self.assertEqual(tool_info.installer_type, InstallerType.MANUAL)
        self.assertIsNone(tool_info.download_url)
        self.assertIsNone(tool_info.checksum)
        self.assertEqual(tool_info.install_args, [])
        self.assertEqual(tool_info.silent_args, [])
        self.assertIsNone(tool_info.registry_path)
        self.assertIsNone(tool_info.executable_name)
        self.assertIsNone(tool_info.min_version)
    
    def test_install_result_defaults(self):
        """Test InstallResult with default values."""
        result = InstallResult(
            tool_name="test_tool",
            success=True,
            status=InstallStatus.INSTALLED,
            message="Success"
        )
        
        self.assertEqual(result.tool_name, "test_tool")
        self.assertTrue(result.success)
        self.assertEqual(result.status, InstallStatus.INSTALLED)
        self.assertEqual(result.message, "Success")
        self.assertIsNone(result.version)
        self.assertIsNone(result.install_path)
        self.assertIsNone(result.error_details)

