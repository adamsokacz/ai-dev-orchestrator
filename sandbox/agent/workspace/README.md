# Program Setup Toolkit

This workspace provides tooling to initialize the project structure required for
the video-to-PLY processing pipeline.

## Components

- `project.actions` – core routines for running the setup workflow.
- `project.cli` – CLI entry point that exposes `init`, `status`, `detect`, and `deps`.
- `project.dependency_scanner` – deterministic dependency detection and reporting.
- `project.installer` – silent Windows-friendly installer with fallback logic.
- `project.pyqt_bridge` – helper that allows PyQt buttons or menu actions to
  invoke the same logic as the CLI.
- `project.logging_util` – JSON logging into `run_artifacts/logs/run.jsonl`.

## Usage

### CLI

```bash
python -m project.cli init --target "/path/with spaces/Ω"
python -m project.cli status --target "/path/with spaces/Ω"
python -m project.cli detect --target "/path/with spaces/Ω"
python -m project.cli deps --output run_artifacts/reports/dependency_report.json
python -m project.cli install --package installer.pkg --target "C:/Program Files/MyApp" --fallback "%LOCALAPPDATA%/MyApp"
```

The commands are idempotent and safe on Windows paths.

### PyQt Integration

```python
from project.pyqt_bridge import PyQtActionBridge

bridge = PyQtActionBridge(on_status=print, on_error=print)
bridge.trigger_setup(Path("C:/Program Files/MyApp"))
bridge.trigger_dependency_scan()
bridge.trigger_install(Path("installer.pkg"))
```

### Logs and Reports

- Logs: `run_artifacts/logs/run.jsonl`
- Dependency report: `run_artifacts/reports/dependency_report.json`
- Report templates: `reports/task_0001.md`, `reports/task_0002.md`, `reports/task_0003.md`

## Testing

Run the automated test suite (compatible with Windows):

```bash
python -m unittest discover -s tests
```
