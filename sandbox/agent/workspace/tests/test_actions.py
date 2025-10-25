import json
import sys
from pathlib import Path
from unittest import TestCase

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.actions import perform_program_setup, summarize_status  # noqa: E402
from project.logging_util import LOG_FILE, read_logs  # noqa: E402


class TestActions(TestCase):
    def setUp(self):
        self.tmp = Path(self._testMethodName + "_dir")
        if self.tmp.exists():
            for child in self.tmp.glob("**/*"):
                if child.is_file():
                    child.unlink()
            for child in sorted(self.tmp.glob("**/*"), reverse=True):
                if child.is_dir():
                    child.rmdir()
            self.tmp.rmdir()
        self.tmp.mkdir()

    def tearDown(self):
        for child in sorted(self.tmp.glob("**/*"), reverse=True):
            if child.is_file():
                child.unlink()
            else:
                child.rmdir()
        self.tmp.rmdir()

    def test_initial_setup_creates_manifest_and_logs(self):
        result = perform_program_setup(self.tmp)
        self.assertTrue(result.created)
        self.assertTrue(result.manifest_path.exists())

        manifest = json.loads(result.manifest_path.read_text(encoding="utf-8"))
        self.assertIn("components", manifest)

        logs = read_logs()
        self.assertTrue(any(entry["event"] == "setup_completed" for entry in logs))

    def test_setup_skips_if_existing_and_no_force(self):
        perform_program_setup(self.tmp)
        result = perform_program_setup(self.tmp)
        self.assertFalse(result.created)

    def test_status_reports_missing_when_not_installed(self):
        status = summarize_status(self.tmp / "missing")
        self.assertEqual(status["status"], "missing")
