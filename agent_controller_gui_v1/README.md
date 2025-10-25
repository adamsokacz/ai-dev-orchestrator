
# Agent Controller GUI v1

PyQt6 GUI that manages software tasks between multiple coding agents via a local HTTP server on `localhost:3000`.

## Features
- Folder picker and Run button to start the web server.
- Endpoints:
  - `POST /role` → assign `developer` or `reviewer` balancing counts.
  - `POST /edit_task` → developer pulls next task from `tasks/` → moved to `in_progress/`.
  - `POST /review_task` → reviewer pulls next task from `in_review/` → moved to `review_progress/`.
- UI shows a scrollable 300x300 list of agents and their assigned task.
- UI rescans the hierarchy on a timer and after each server action.
- Scrum-style folders under the selected folder:
  - `tasks/`, `in_progress/`, `in_review/`, `review_progress/`, `manual_review/`, `completed/`

## Quick start
1. Run `setup.bat` (downloads embedded Python, bootstraps pip, installs requirements).
2. Run `run.bat`.
3. In the app, choose the `agent_controller/` folder, then click **Run**.

## Notes
- The server moves files when *assigning* tasks into the progress folders. Agents are expected to move files on completion as per your agent logic.
- `entrypoint.md` template is provided in `agent_controller/templates/entrypoint.md` for your agents to follow.


## v1.1 updates
- Atomic task claiming via `.lock` files to avoid races.
- Persistent assignments saved under `.state/app_state.json`.
- `/submit_review` endpoint moves files based on rating threshold and appends review block.
- `/logs` endpoint and GUI log panel.
- `/shutdown` endpoint and Stop button in GUI.
- Threaded Flask server for concurrent agent calls.
- Basic input validation and path normalization in JSON outputs.


## Cross-Platform Usage (v1.2)
Fully compatible with macOS, Linux, and Windows.

### Windows
1. Run `setup.bat`
2. Run `run.bat`

### macOS / Linux
1. `chmod +x setup.sh run.sh`
2. `./setup.sh`
3. `./run.sh`

Creates a local venv in `python_env/` and launches the GUI and Flask server.
