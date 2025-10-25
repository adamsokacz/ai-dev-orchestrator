import json
import os
import sys
import tempfile
from pathlib import Path
from unittest import TestCase

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.dependency_scanner import (  # noqa: E402
    KNOWN_DEPENDENCIES,
    generate_report,
    run_dependency_scan,
    write_report,
)


class TestDependencyScanner(TestCase):
    def setUp(self):
        self.env = {
            "PATH": os.pathsep.join(["/tmp/bin", "/usr/bin", "/usr/bin"]),  # dup entry
            "ProgramFiles": "C:/Program Files",
        }

    def test_generate_report_is_deterministic(self):
        report_1 = generate_report(env=self.env)
        report_2 = generate_report(env=self.env)
        self.assertEqual(report_1["path_entries"], report_2["path_entries"])
        dependency_names = [item["name"] for item in report_1["dependencies"]]
        self.assertEqual(sorted(KNOWN_DEPENDENCIES), dependency_names)

    def test_write_report_creates_json(self):
        report = generate_report(env=self.env)
        with tempfile.TemporaryDirectory() as tmpdir:
            output = Path(tmpdir) / "report.json"
            write_report(report, output_path=output)
            written = json.loads(output.read_text(encoding="utf-8"))
            self.assertIn("dependencies", written)

    def test_run_dependency_scan_uses_default_output(self):
        # Ensure file is created under run_artifacts/reports
        run_dependency_scan(env=self.env)
        default_path = WORKSPACE_ROOT / "run_artifacts" / "reports" / "dependency_report.json"
        self.assertTrue(default_path.exists())
