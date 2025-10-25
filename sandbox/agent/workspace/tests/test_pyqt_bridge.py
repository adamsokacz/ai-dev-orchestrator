import sys
from pathlib import Path
from unittest import TestCase

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.pyqt_bridge import PyQtActionBridge  # noqa: E402


class TestPyQtBridge(TestCase):
    def setUp(self):
        self.target = WORKSPACE_ROOT / "pyqt_target"
        if self.target.exists():
            for path in sorted(self.target.glob("**/*"), reverse=True):
                if path.is_file():
                    path.unlink()
                else:
                    path.rmdir()
            self.target.rmdir()

    def tearDown(self):
        if self.target.exists():
            for path in sorted(self.target.glob("**/*"), reverse=True):
                if path.is_file():
                    path.unlink()
                else:
                    path.rmdir()
            self.target.rmdir()

    def test_bridge_runs_setup(self):
        messages = []

        bridge = PyQtActionBridge(
            on_status=lambda msg: messages.append(msg),
            on_error=lambda msg: messages.append(f"ERR:{msg}"),
        )

        bridge.trigger_setup(self.target)
        self.assertTrue(any("Setup completed" in message for message in messages))

        bridge.trigger_status(self.target)
        self.assertTrue(any("ready" in message for message in messages))

    def test_dependency_scan(self):
        messages = []
        bridge = PyQtActionBridge(on_status=lambda msg: messages.append(msg))
        bridge.trigger_dependency_scan()
        self.assertTrue(any("Dependency report generated." in message for message in messages))
