
import os
import json
import threading
from collections import defaultdict
from datetime import datetime

_lock = threading.Lock()
_agent_roles = {}          # agent_id -> role
_agent_tasks = {}          # agent_id -> task file name
_role_counts = defaultdict(int)  # role -> count
_agent_metadata = {}       # agent_id -> {created_at, last_seen, persistent_id}
_root = None
_state_file = None
_log_buffer = []  # in-memory recent logs

def init_state(root_folder: str):
    global _root, _state_file
    _root = root_folder
    st_dir = os.path.join(_root, ".state")
    os.makedirs(st_dir, exist_ok=True)
    _state_file = os.path.join(st_dir, "app_state.json")
    _load()

def _load():
    # Don't load agent data - agents should re-initialize on reboot
    # Only load non-agent state if needed in the future
    pass

def _save():
    # Don't save agent data - agents should re-initialize on reboot
    # Only save non-agent state if needed in the future
    pass

def log(msg: str):
    ts = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    line = f"[{ts}] {msg}"
    with _lock:
        _log_buffer.append(line)
        if len(_log_buffer) > 500:
            _log_buffer.pop(0)
    return line

def get_logs():
    with _lock:
        return list(_log_buffer)

def assign_role(agent_id: str, root_folder: str = None) -> str:
    print(f"assign_role called with agent_id: {agent_id}, root_folder: {root_folder}")
    with _lock:
        # Get or create persistent agent ID (without nested lock)
        persistent_id = _get_or_create_persistent_agent_id_no_lock(agent_id)
        print(f"Persistent ID: {persistent_id}")
        
        # If agent already has a role, return it
        if persistent_id in _agent_roles:
            print(f"Agent {persistent_id} already has role: {_agent_roles[persistent_id]}")
            return _agent_roles[persistent_id]
        
        # Get task distribution to determine proportional assignment
        print("Getting task proportions...")
        dev_tasks, rev_tasks = _get_task_proportions(root_folder)
        print(f"Task proportions - dev: {dev_tasks}, rev: {rev_tasks}")
        
        # Calculate current agent distribution
        devs = sum(1 for r in _agent_roles.values() if r == "developer")
        revs = sum(1 for r in _agent_roles.values() if r == "reviewer")
        print(f"Current agents - dev: {devs}, rev: {revs}")
        
        # Determine role based on task proportions and current agent distribution
        print("Calculating proportional role...")
        role = _calculate_proportional_role(dev_tasks, rev_tasks, devs, revs)
        print(f"Assigned role: {role}")
        
        _agent_roles[persistent_id] = role
        _role_counts[role] += 1
        # Don't save - agents should re-initialize on reboot
        return role

def _get_task_proportions(root_folder: str = None):
    """Calculate the proportion of developer vs reviewer tasks in the system"""
    if not root_folder or not os.path.exists(root_folder):
        return 1, 1  # Default 1:1 ratio if no root folder or folder doesn't exist
    
    try:
        from ..utils.fs import scan_hierarchy
        print(f"Scanning hierarchy for folder: {root_folder}")
        hierarchy = scan_hierarchy(root_folder)
        print(f"Hierarchy result: {hierarchy}")
        
        # Developer tasks: tasks in 'tasks/' folder (waiting to be developed)
        dev_tasks = len(hierarchy.get("tasks", []))
        
        # Reviewer tasks: tasks in 'in_review/' folder (waiting to be reviewed)
        rev_tasks = len(hierarchy.get("in_review", []))
        
        print(f"Task counts - dev: {dev_tasks}, rev: {rev_tasks}")
        
        # If no tasks in either category, default to 1:1
        if dev_tasks == 0 and rev_tasks == 0:
            return 1, 1
            
        return dev_tasks, rev_tasks
    except Exception as e:
        print(f"Error scanning hierarchy: {e}")
        import traceback
        traceback.print_exc()
        return 1, 1  # Fallback to 1:1 ratio

def _calculate_proportional_role(dev_tasks: int, rev_tasks: int, current_devs: int, current_revs: int):
    """Calculate which role to assign based on review backlog management.
    Prioritizes keeping review backlog under 10 tasks while allowing unlimited development."""
    
    MAX_REVIEW_BACKLOG = 10
    
    print(f"Review backlog management:")
    print(f"  Development tasks: {dev_tasks}")
    print(f"  Review tasks: {rev_tasks}")
    print(f"  Current agents - dev: {current_devs}, rev: {current_revs}")
    print(f"  Max review backlog: {MAX_REVIEW_BACKLOG}")
    
    # If no tasks at all, default to developer
    if dev_tasks == 0 and rev_tasks == 0:
        print("  -> No tasks available, assigning DEVELOPER")
        return "developer"
    
    # If no development tasks, assign reviewer
    if dev_tasks == 0:
        print("  -> No development tasks, assigning REVIEWER")
        return "reviewer"
    
    # If no review tasks, assign developer
    if rev_tasks == 0:
        print("  -> No review tasks, assigning DEVELOPER")
        return "developer"
    
    # Check if review backlog is manageable
    if rev_tasks <= MAX_REVIEW_BACKLOG:
        print(f"  -> Review backlog ({rev_tasks}) is manageable (≤{MAX_REVIEW_BACKLOG})")
        
        # Calculate current reviewer capacity
        total_agents = current_devs + current_revs
        if total_agents == 0:
            # First agent - assign developer to start development
            print("  -> First agent, assigning DEVELOPER to start development")
            return "developer"
        
        current_rev_ratio = current_revs / total_agents
        
        # If we have enough reviewers (≥20% of agents), assign developer
        if current_rev_ratio >= 0.2:
            print(f"  -> Sufficient reviewers ({current_rev_ratio:.1%}), assigning DEVELOPER")
            return "developer"
        else:
            print(f"  -> Need more reviewers ({current_rev_ratio:.1%} < 20%), assigning REVIEWER")
            return "reviewer"
    
    else:
        # Review backlog is too high (>10), prioritize reviewers
        print(f"  -> Review backlog ({rev_tasks}) exceeds limit ({MAX_REVIEW_BACKLOG}), assigning REVIEWER")
        return "reviewer"

def set_task(agent_id: str, task_name: str | None):
    with _lock:
        if task_name is None:
            _agent_tasks.pop(agent_id, None)
        else:
            _agent_tasks[agent_id] = task_name
        # Don't save - agents should re-initialize on reboot

def get_assignments_snapshot():
    with _lock:
        out = {}
        for a in set(list(_agent_roles.keys()) + list(_agent_tasks.keys())):
            out[a] = {
                "role": _agent_roles.get(a),
                "task": _agent_tasks.get(a)
            }
        return out

def get_or_create_persistent_agent_id(agent_id: str) -> str:
    """Get or create a persistent agent ID, handling ID changes gracefully"""
    print(f"get_or_create_persistent_agent_id called with: {agent_id}")
    print("Acquiring lock...")
    with _lock:
        return _get_or_create_persistent_agent_id_no_lock(agent_id)

def _get_or_create_persistent_agent_id_no_lock(agent_id: str) -> str:
    """Get or create a persistent agent ID without acquiring lock (assumes lock is already held)"""
    print("Lock acquired")
    # If agent already exists, return their current ID
    if agent_id in _agent_roles:
        print(f"Agent {agent_id} already exists")
        _update_agent_last_seen(agent_id)
        return agent_id
    
    print("Agent doesn't exist, creating new...")
    # Check if this might be a returning agent with a new ID
    # Look for agents with similar patterns or check if we should create a new persistent ID
    persistent_id = _find_or_create_persistent_id(agent_id)
    print(f"Persistent ID created: {persistent_id}")
    
    # Update metadata
    _update_agent_metadata(persistent_id)
    print("Metadata updated")
    
    return persistent_id

def _find_or_create_persistent_id(agent_id: str) -> str:
    """Find existing persistent ID or create new one with collision detection"""
    import time
    import random
    
    # If the agent_id is not already in use, use it as-is
    if agent_id not in _agent_roles:
        print(f"Using provided agent_id: {agent_id}")
        return agent_id
    
    # If agent_id is already in use, generate a unique one
    print(f"Agent ID '{agent_id}' already in use, generating unique ID...")
    
    # Try to create a unique ID by appending timestamp and random number
    timestamp = int(time.time() * 1000)  # milliseconds for uniqueness
    random_suffix = random.randint(100, 999)
    
    # Try different patterns to ensure uniqueness
    patterns = [
        f"{agent_id}_{timestamp}",
        f"{agent_id}_{timestamp}_{random_suffix}",
        f"{agent_id}_agent_{random_suffix}",
        f"agent_{timestamp}_{random_suffix}"
    ]
    
    for pattern in patterns:
        if pattern not in _agent_roles:
            print(f"Generated unique ID: {pattern}")
            return pattern
    
    # Fallback: use timestamp with random if all patterns fail
    fallback_id = f"agent_{timestamp}_{random.randint(1000, 9999)}"
    print(f"Using fallback unique ID: {fallback_id}")
    return fallback_id

def _update_agent_metadata(agent_id: str):
    """Update agent metadata with current timestamp"""
    print(f"_update_agent_metadata called with: {agent_id}")
    now = datetime.utcnow().isoformat()
    print(f"Current time: {now}")
    if agent_id not in _agent_metadata:
        print("Creating new metadata entry")
        _agent_metadata[agent_id] = {
            "created_at": now,
            "last_seen": now,
            "persistent_id": agent_id
        }
    else:
        print("Updating existing metadata")
        _agent_metadata[agent_id]["last_seen"] = now
    print("Metadata update complete")

def _update_agent_last_seen(agent_id: str):
    """Update the last_seen timestamp for an existing agent"""
    if agent_id in _agent_metadata:
        _agent_metadata[agent_id]["last_seen"] = datetime.utcnow().isoformat()

def get_agent_metadata(agent_id: str = None):
    """Get metadata for a specific agent or all agents"""
    with _lock:
        if agent_id:
            return _agent_metadata.get(agent_id, {})
        return dict(_agent_metadata)

def cleanup_inactive_agents(max_inactive_hours: int = 24):
    """Remove agents that haven't been seen for a specified time"""
    with _lock:
        cutoff_time = datetime.utcnow().timestamp() - (max_inactive_hours * 3600)
        inactive_agents = []
        
        for agent_id, metadata in _agent_metadata.items():
            try:
                last_seen = datetime.fromisoformat(metadata["last_seen"]).timestamp()
                if last_seen < cutoff_time:
                    inactive_agents.append(agent_id)
            except (KeyError, ValueError):
                # If we can't parse the timestamp, consider it inactive
                inactive_agents.append(agent_id)
        
        # Remove inactive agents
        for agent_id in inactive_agents:
            _agent_roles.pop(agent_id, None)
            _agent_tasks.pop(agent_id, None)
            _agent_metadata.pop(agent_id, None)
            # Recalculate role counts
            _role_counts.clear()
            for role in _agent_roles.values():
                _role_counts[role] += 1
        
        if inactive_agents:
            # Don't save - agents should re-initialize on reboot
            return inactive_agents
        return []
