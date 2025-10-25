# Agent Controller GUI — Outline

## 1. Core Features
- **Local Web Server (Flask):** Provides REST endpoints for agents at `localhost:3000`.
- **PyQt6 GUI:** User-facing interface for controlling and monitoring active agents and tasks.
- **Task Management:** Moves YAML-based tasks across folders representing workflow states (`tasks/`, `in_progress/`, `in_review/`, etc.).
- **Balanced Role Assignment:** Automatically assigns equal numbers of developers and reviewers.
- **Atomic Task Claiming:** Prevents race conditions using `.lock` files.
- **Persistent State:** Saves agent-role and task mappings in `.state/app_state.json`.
- **Review Submission Flow:** `/submit_review` endpoint routes reviewed tasks based on rating.
- **Logging System:** Server logs accessible in GUI via `/logs` endpoint.
- **Cross-Platform:** Fully functional on Windows (`.bat`) and macOS/Linux (`.sh`).
- **Secure Input Handling:** Sanitizes `agent_id` and validates JSON data.

## 2. User Journey
1. **Setup:**
   - Run `setup.bat` (Windows) or `./setup.sh` (macOS/Linux) to install dependencies.
2. **Start Application:**
   - Run `run.bat` or `./run.sh` to launch the PyQt6 GUI.
3. **Folder Selection:**
   - User selects the root folder containing the scrum-style hierarchy.
4. **Server Initialization:**
   - Clicking **Run** starts the Flask server at `localhost:3000`.
   - The **Stop** button halts the server gracefully.
5. **Agent Interaction:**
   - External agents request roles via `POST /role`.
   - Developers pull tasks from `/edit_task`; reviewers from `/review_task`.
   - Agents move YAML task files as they complete or review work.
6. **Monitoring:**
   - GUI updates every 2 seconds showing each agent’s role and assigned task.
   - Optional log view displays server-side actions in real time.
7. **Review Completion:**
   - Reviewer agents submit results via `/submit_review`.
   - Tasks are automatically moved back to `tasks/` or onward to `manual_review/`.

## 3. Implementation Summary
- **Language & Frameworks:** Python 3.12, Flask, PyQt6, YAML.
- **Architecture:**
  - `app/main.py` → GUI entrypoint.
  - `server/http_server.py` → Flask server thread.
  - `server/state.py` → Persistent storage and logging.
  - `utils/fs.py` → Filesystem operations and atomic moves.
  - `ui/main_window.py` → GUI logic and live updates.
- **Thread Model:** Flask runs in a background daemon thread; GUI remains responsive.
- **Portability:** Uses `os.path` and forward-slash normalization for JSON responses.
- **Packaging:**
  - `setup.bat` / `setup.sh` → Creates isolated environment and installs requirements.
  - `run.bat` / `run.sh` → Executes GUI.
- **Extensibility:**
  - Add custom roles or endpoints easily through `server/http_server.py`.
  - Add metrics, authentication, or multi-folder management with minimal modification.

## 4. Workflow Summary
```text
tasks/ → in_progress/ → in_review/ → review_progress/
→ (rating < 90%) → tasks/
→ (rating ≥ 90%) → manual_review/ → completed/
```

## 5. Intended Use
- Manage autonomous coding/review agents.
- Provide transparent task tracking for AI or human-assisted pipelines.
- Serve as an adaptable foundation for multi-agent orchestration systems.
