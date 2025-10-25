import os
import sys
import tempfile
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.installer import (  # noqa: E402
    InstallResult,
    InstallationError,
    install_toolchain,
)


class TestInstaller(TestCase):
    def setUp(self):
        self.package_dir = tempfile.TemporaryDirectory()
        self.package_path = Path(self.package_dir.name) / "toolchain.pkg"
        self.package_path.write_bytes(b"dummy-content")
        self.env = {
            "ProgramFiles": str(Path(self.package_dir.name) / "Program Files"),
            "LOCALAPPDATA": str(Path(self.package_dir.name) / "LocalAppData"),
        }

    def tearDown(self):
        self.package_dir.cleanup()

    def test_installation_success(self):
        preferred = Path(self.package_dir.name) / "install_root"
        result = install_toolchain(
            self.package_path,
            preferred_path=preferred,
            env=self.env,
        )
        self.assertIsInstance(result, InstallResult)
        self.assertTrue(result.success)
        self.assertFalse(result.used_fallback)
        manifest = preferred / "toolchain_manifest.json"
        self.assertTrue(manifest.exists())

    def test_installation_fallback_on_permission_error(self):
        preferred = Path(self.package_dir.name) / "prefer"
        fallback = Path(self.package_dir.name) / "fallback"

        def mock_ensure(path, *, force):
            if path == preferred:
                raise PermissionError("no access")
            path.mkdir(parents=True, exist_ok=True)
            return True

        with mock.patch("project.installer._ensure_target_dir", side_effect=mock_ensure):
            result = install_toolchain(
                self.package_path,
                preferred_path=preferred,
                fallback_path=fallback,
                env=self.env,
            )
        self.assertTrue(result.used_fallback)
        self.assertTrue((fallback / "toolchain_manifest.json").exists())

    def test_missing_package_raises(self):
        with self.assertRaises(InstallationError):
            install_toolchain(Path("missing.pkg"))
