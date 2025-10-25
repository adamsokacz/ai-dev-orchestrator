
import os
import threading
import re
import time
from flask import Flask, request, jsonify
from .state import assign_role, set_task, init_state, log, get_logs
from ..utils.fs import pick_next_file, move_file, ensure_hierarchy, norm_json_path

SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
_agent_counter = 0
_counter_lock = threading.Lock()

def _safe_agent_id(val: str) -> str:
    if not isinstance(val, str): 
        return _generate_unique_id()
    if SAFE_ID.match(val):
        return val
    return _generate_unique_id()

def _generate_unique_id() -> str:
    global _agent_counter
    with _counter_lock:
        _agent_counter += 1
        timestamp = int(time.time() * 1000) % 100000  # Last 5 digits of timestamp
        return f"agent_{timestamp}_{_agent_counter}"

class ServerThread(threading.Thread):
    def __init__(self, root_folder: str, events):
        super().__init__(daemon=True)
        self.root = root_folder
        self.agent_folder = os.path.join(root_folder, "agent")
        self.events = events
        self.app = Flask(__name__)
        ensure_hierarchy(self.agent_folder)  # Use agent folder for hierarchy
        init_state(self.agent_folder)  # Use agent folder for state
        
        # Create workspace directory for agent development
        workspace_dir = os.path.join(self.agent_folder, "workspace")
        os.makedirs(workspace_dir, exist_ok=True)
        self._setup_routes()

    def _setup_routes(self):
        app = self.app
        root = self.root
        agent_folder = self.agent_folder
        events = self.events

        @app.get("/help")
        def help_route():
            return jsonify({
                "endpoints": ["/assign", "/submit_review", "/logs", "/agents", "/agents/<id>", "/help", "/shutdown"],
                "notes": "Use JSON. agent_id must be simple ascii [A-Za-z0-9_.-]. Agent IDs are persistent across server restarts. Compatible with editor agents like Cursor.",
                "usage": "Any compatible agent can call /assign to get tasks. No Ollama or spawned agents required."
            })

        @app.get("/logs")
        def logs_route():
            return jsonify({"logs": get_logs()})

        @app.get("/agents")
        def agents_route():
            from .state import get_agent_metadata, cleanup_inactive_agents
            # Clean up inactive agents (older than 24 hours)
            inactive = cleanup_inactive_agents(24)
            if inactive:
                log(f"CLEANUP Removed {len(inactive)} inactive agents: {inactive}")
            return jsonify({"agents": get_agent_metadata()})

        @app.get("/agents/<agent_id>")
        def agent_route(agent_id):
            from .state import get_agent_metadata
            metadata = get_agent_metadata(agent_id)
            if not metadata:
                return jsonify({"error": "Agent not found"}), 404
            return jsonify({"agent_id": agent_id, "metadata": metadata})

        @app.post("/assign")
        def assign():
            try:
                data = request.get_json(silent=True) or {}
                original_id = data.get("agent_id")
                agent_id = _safe_agent_id(original_id or "anon")
                
                # Get the persistent ID that was actually assigned
                from .state import get_or_create_persistent_agent_id
                persistent_id = get_or_create_persistent_agent_id(agent_id)
                
                # Assign role
                original_role = assign_role(agent_id, agent_folder)
                role = original_role
                
                # Try to get a task based on role
                task_response = None
                if role == "developer":
                    # Look for development tasks
                    src_dir = os.path.join(agent_folder, "tasks")
                    dst_dir = os.path.join(agent_folder, "in_progress")
                    task_path = pick_next_file(src_dir, ext=(".yml",".yaml"))
                    if task_path:
                        new_path = move_file(task_path, dst_dir)
                        set_task(agent_id, os.path.basename(new_path))
                        task_response = {
                            "task_file": os.path.basename(new_path),
                            "task_path": norm_json_path(new_path),
                            "task_type": "development"
                        }
                        log(f"TASK_ASSIGN {persistent_id} -> {new_path}")
                    else:
                        # No development tasks, try reassigning to reviewer
                        log(f"No dev tasks for {persistent_id}, trying reviewer role")
                        role = "reviewer"
                        src_dir = os.path.join(agent_folder, "in_review")
                        dst_dir = os.path.join(agent_folder, "review_progress")
                        task_path = pick_next_file(src_dir, ext=(".yml",".yaml"))
                        if task_path:
                            new_path = move_file(task_path, dst_dir)
                            set_task(agent_id, os.path.basename(new_path))
                            task_response = {
                                "task_file": os.path.basename(new_path),
                                "task_path": norm_json_path(new_path),
                                "task_type": "review"
                            }
                            log(f"REASSIGN {persistent_id} -> reviewer with task {new_path}")
                elif role == "reviewer":
                    # Look for review tasks
                    src_dir = os.path.join(agent_folder, "in_review")
                    dst_dir = os.path.join(agent_folder, "review_progress")
                    task_path = pick_next_file(src_dir, ext=(".yml",".yaml"))
                    if task_path:
                        new_path = move_file(task_path, dst_dir)
                        set_task(agent_id, os.path.basename(new_path))
                        task_response = {
                            "task_file": os.path.basename(new_path),
                            "task_path": norm_json_path(new_path),
                            "task_type": "review"
                        }
                        log(f"TASK_ASSIGN {persistent_id} -> {new_path}")
                    else:
                        # No review tasks, try reassigning to developer
                        log(f"No review tasks for {persistent_id}, trying developer role")
                        role = "developer"
                        src_dir = os.path.join(agent_folder, "tasks")
                        dst_dir = os.path.join(agent_folder, "in_progress")
                        task_path = pick_next_file(src_dir, ext=(".yml",".yaml"))
                        if task_path:
                            new_path = move_file(task_path, dst_dir)
                            set_task(agent_id, os.path.basename(new_path))
                            task_response = {
                                "task_file": os.path.basename(new_path),
                                "task_path": norm_json_path(new_path),
                                "task_type": "development"
                            }
                            log(f"REASSIGN {persistent_id} -> developer with task {new_path}")
                
                # Prepare response
                response = {
                    "agent_id": persistent_id,
                    "role": role,
                    "status": "assigned" if task_response else "waiting"
                }
                
                if task_response:
                    response.update(task_response)
                    response["entrypoint_md"] = norm_json_path(os.path.join(agent_folder, "entrypoint.md"))
                    
                    if role == "developer":
                        response["message"] = "Proceed with development, then move to in_review."
                    elif role == "reviewer":
                        response["message"] = "Review and rate 1-100, then POST /submit_review."
                    
                    # Check if this was a reassignment
                    if original_role != role:
                        response["reassigned"] = True
                        response["original_role"] = original_role
                        response["message"] += f" (Reassigned from {original_role} due to no tasks available)"
                else:
                    response["message"] = "No tasks available in any role, retry in 10 seconds"
                    response["retry_seconds"] = 10
                
                if original_id != persistent_id:
                    response["note"] = f"Assigned persistent ID: {persistent_id}"
                
                log(f"ASSIGN {persistent_id} -> {role} ({'with task' if task_response else 'waiting'})")
                events.data_changed.emit()
                return jsonify(response)
                
            except Exception as e:
                log(f"ERROR in /assign endpoint: {e}")
                return jsonify({"error": f"Server error: {e}"}), 500

        @app.post("/submit_review")
        def submit_review():
            data = request.get_json(silent=True) or {}
            agent_id = _safe_agent_id(data.get("agent_id") or "anon")
            rating = int(data.get("rating", -1))
            comments = str(data.get("comments", "")).strip()
            filename = str(data.get("task_file", "")).strip()
            if rating < 0 or rating > 100 or not filename:
                return jsonify({"status":"error","message":"Invalid rating or task_file"}), 400

            cur_path = os.path.join(agent_folder, "review_progress", filename)
            if not os.path.exists(cur_path):
                # allow from in_review if agent forgot to claim
                alt = os.path.join(agent_folder, "in_review", filename)
                if os.path.exists(alt):
                    cur_path = alt
                else:
                    return jsonify({"status":"error","message":"task_file not found"}), 404

            # append review block to YAML as comments
            try:
                with open(cur_path, "a", encoding="utf-8") as f:
                    f.write("\n# review:\n")
                    f.write(f"#   by: {agent_id}\n")
                    f.write(f"#   rating: {rating}\n")
                    if comments:
                        for line in comments.splitlines():
                            f.write(f"#   comment: {line}\n")
            except Exception as e:
                return jsonify({"status":"error","message":f"append failed: {e}"}), 500

            # move per threshold
            if rating >= 90:
                dst_dir = os.path.join(agent_folder, "manual_review")
            else:
                dst_dir = os.path.join(agent_folder, "tasks")
            new_path = move_file(cur_path, dst_dir)
            log(f"REVIEW_SUBMIT {agent_id} rating={rating} -> {new_path}")
            events.data_changed.emit()
            return jsonify({"status":"ok","moved_to": norm_json_path(new_path)})

        @app.post("/shutdown")
        def shutdown():
            func = request.environ.get("werkzeug.server.shutdown")
            if func is None:
                return "not running werkzeug", 400
            log("SERVER_SHUTDOWN requested")
            func()
            return "shutting down", 200

    def run(self):
        self.app.run(host="127.0.0.1", port=3000, debug=False, use_reloader=False, threaded=True)
