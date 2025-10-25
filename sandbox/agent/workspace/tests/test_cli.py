import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import TestCase

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]


def _remove_tree(path: Path) -> None:
    if not path.exists():
        return
    for child in sorted(path.glob("**/*"), reverse=True):
        if child.is_file():
            child.unlink()
        else:
            child.rmdir()
    path.rmdir()


class TestCLI(TestCase):
    def setUp(self):
        self.target = WORKSPACE_ROOT / "tmp Install Ω"
        _remove_tree(self.target)

    def tearDown(self):
        _remove_tree(self.target)

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        cmd = [sys.executable, "-m", "project.cli", *args]
        return subprocess.run(cmd, capture_output=True, text=True, cwd=WORKSPACE_ROOT)

    def test_init_and_status(self):
        result = self._run("init", "--target", str(self.target))
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        data = json.loads(result.stdout)
        self.assertTrue(data["created"])

        status = self._run("status", "--target", str(self.target))
        self.assertEqual(status.returncode, 0)
        status_data = json.loads(status.stdout)
        self.assertEqual(status_data["status"], "ready")

    def test_detect_logs_event(self):
        self._run("init", "--target", str(self.target))
        detect = self._run("detect", "--target", str(self.target))
        self.assertEqual(detect.returncode, 0)

    def test_deps_command_generates_report(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "deps.json"
            result = self._run("deps", "--output", str(output))
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            data = json.loads(result.stdout)
            self.assertIn("dependencies", data)
            self.assertTrue(output.exists())

    def test_install_command(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            package = Path(tmpdir) / "package.bin"
            package.write_bytes(b"toolchain")
            target = Path(tmpdir) / "prefer"
            fallback = Path(tmpdir) / "fallback"

            result = self._run(
                "install",
                "--package",
                str(package),
                "--target",
                str(target),
                "--fallback",
                str(fallback),
            )
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            data = json.loads(result.stdout)
            self.assertIn("target", data)
            manifest = Path(data["target"]) / "toolchain_manifest.json"
            self.assertTrue(manifest.exists())
