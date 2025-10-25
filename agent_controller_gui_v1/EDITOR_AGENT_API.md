# Editor Agent API Documentation

This document describes how editor agents (like Cursor) can interact with the Agent Controller to coordinate tasks.

## Overview

The Agent Controller provides a simple REST API that any compatible agent can use to:
- Get task assignments
- Submit completed work
- Coordinate with other agents

**No Ollama or spawned agents required** - the controller just coordinates tasks.

## API Endpoints

### Base URL
```
http://localhost:3000
```

### 1. Get Task Assignment
**Endpoint:** `POST /assign`

**Request:**
```json
{
  "agent_id": "your_agent_id"
}
```

**Response (with task):**
```json
{
  "agent_id": "persistent_agent_id",
  "role": "developer",
  "status": "assigned",
  "task_file": "task_001.yml",
  "task_path": "/path/to/task",
  "task_type": "development",
  "entrypoint_md": "/path/to/entrypoint.md",
  "message": "Proceed with development, then move to in_review."
}
```

**Response (no tasks available):**
```json
{
  "agent_id": "persistent_agent_id",
  "role": "developer",
  "status": "waiting",
  "message": "No tasks available, retry in 10 seconds",
  "retry_seconds": 10
}
```

### 2. Submit Review
**Endpoint:** `POST /submit_review`

**Request:**
```json
{
  "agent_id": "your_agent_id",
  "task_file": "task_001.yml",
  "rating": 85,
  "comments": "Good implementation, minor improvements needed"
}
```

**Response:**
```json
{
  "status": "ok",
  "moved_to": "/path/to/final/location"
}
```

### 3. Get Available Agents
**Endpoint:** `GET /agents`

**Response:**
```json
{
  "agents": {
    "agent_123": {
      "role": "developer",
      "task": "task_001.yml",
      "last_seen": "2024-01-01T12:00:00Z"
    }
  }
}
```

### 4. Get Logs
**Endpoint:** `GET /logs`

**Response:**
```json
{
  "logs": [
    "Agent agent_123 assigned role: developer",
    "Task task_001.yml claimed by agent_123"
  ]
}
```

## Workflow for Editor Agents

### 1. Basic Task Processing
```python
import requests
import time

def process_tasks():
    agent_id = "cursor_agent_001"
    base_url = "http://localhost:3000"
    
    while True:
        # Get task assignment
        response = requests.post(f"{base_url}/assign", 
                               json={"agent_id": agent_id})
        
        if response.status_code == 200:
            data = response.json()
            
            if data.get("status") == "assigned":
                # Process the task
                task_file = data.get("task_file")
                task_path = data.get("task_path")
                role = data.get("role")
                
                print(f"Assigned {role} task: {task_file}")
                
                # Your task processing logic here
                # IMPORTANT: Only develop code in agent/workspace/ directory
                # Do not modify files outside the workspace
                # ...
                
                # If role is "reviewer", submit review
                if role == "reviewer":
                    requests.post(f"{base_url}/submit_review", json={
                        "agent_id": agent_id,
                        "task_file": task_file,
                        "rating": 85,
                        "comments": "Task completed successfully"
                    })
            else:
                print("No tasks available, waiting...")
                time.sleep(data.get("retry_seconds", 10))
        else:
            print(f"Error: {response.status_code}")
            time.sleep(10)
```

### 2. Cursor Integration Example
```javascript
// Cursor extension or script
async function getTaskFromController() {
    const response = await fetch('http://localhost:3000/assign', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ agent_id: 'cursor_agent' })
    });
    
    const task = await response.json();
    
    if (task.status === 'assigned') {
        // Open the task file in Cursor
        await vscode.workspace.openTextDocument(task.task_path);
        
        // Show task details
        vscode.window.showInformationMessage(
            `Task: ${task.task_file} | Role: ${task.role}`
        );
    }
}
```

## Task File Structure

Tasks are YAML files with the following structure:

```yaml
title: "Task Title"
description: "Task description"
priority: "high|medium|low"
acceptance_criteria:
  - "Criterion 1"
  - "Criterion 2"
review_checklist:
  - "Check item 1"
  - "Check item 2"
```

## Directory Structure

The agent controller expects this structure in your project:

```
your-project/
├── agent/                    # Agent system folder
│   ├── entrypoint.md        # Agent instructions
│   ├── workspace/           # Development workspace (agents work here)
│   ├── tasks/              # New tasks (YAML files)
│   ├── in_progress/        # Tasks being worked on
│   ├── in_review/          # Tasks ready for review
│   ├── review_progress/    # Tasks being reviewed
│   ├── completed/          # Completed tasks
│   └── manual_review/      # High-quality tasks
└── (your project files)
```

## Getting Started

1. **Start the Agent Controller:**
   ```bash
   ./start_agent_controller.sh
   ```

2. **Select your project folder** (must have `agent/` folder)

3. **Start the server** (no Ollama required)

4. **Connect your editor agent** using the API endpoints above

## Benefits

- **No Ollama required** - works with any compatible agent
- **Simple REST API** - easy to integrate
- **Task coordination** - multiple agents can work together
- **Editor integration** - works with Cursor, VS Code, etc.
- **Flexible workflow** - adapt to your needs

## Example Integrations

- **Cursor**: Use the API to get tasks and show them in the editor
- **VS Code**: Create an extension that polls for tasks
- **CLI Tools**: Simple scripts that process tasks
- **Web Interfaces**: Build web dashboards for task management

The system is designed to be simple and flexible - any agent that can make HTTP requests can participate!
