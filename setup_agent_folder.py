#!/usr/bin/env python3
"""
Setup script to create the agent folder structure with entrypoint.md
"""

import os
import sys
from pathlib import Path

def create_agent_folder_structure(project_path):
    """Create the agent folder structure with entrypoint.md"""
    
    # Create agent folder
    agent_folder = Path(project_path) / "agent"
    agent_folder.mkdir(exist_ok=True)
    
    # Create task directories
    task_dirs = [
        "tasks",
        "in_progress", 
        "in_review",
        "review_progress",
        "completed",
        "manual_review",
        "templates",
        "workspace"  # Directory for agent development
    ]
    
    for dir_name in task_dirs:
        (agent_folder / dir_name).mkdir(exist_ok=True)
        print(f"Created directory: {agent_folder / dir_name}")
    
    # Create entrypoint.md
    entrypoint_content = """# Agent Entrypoint

This is the entrypoint file for the agent system. This file contains instructions and context for AI agents working on tasks in this project.

## Project Context

This project uses an agent-based workflow where:
- **Developers** implement tasks from the `tasks/` folder
- **Reviewers** review completed work from the `in_review/` folder
- Tasks flow through: `tasks/` → `in_progress/` → `in_review/` → `completed/`

## Agent Workflow

### Unified Assignment System:
1. **Request Assignment**: Call `/assign` endpoint with your `agent_id`
2. **Receive Role & Task**: Get both your role (developer/reviewer) and task in one response
3. **Process Assignment**: Work on the assigned task based on your role
4. **Submit Results**: Complete your work and submit results

### API Endpoints:

#### `/assign` - Get Role and Task Assignment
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

#### `/submit_review` - Submit Review Results
**Request:**
```json
{
  "agent_id": "your_agent_id",
  "task_file": "task_001.yml",
  "rating": 85,
  "comments": "Good implementation, minor improvements needed"
}
```

## Instructions for Agents

### For Developer Agents:
1. Call `/assign` endpoint to get role and task
2. Read the task requirements carefully
3. **IMPORTANT: Only develop code in the `workspace/` directory**
   - All new files, modifications, and development work must be done in `agent/workspace/`
   - Do not modify files outside the workspace directory
   - Keep the main project files untouched
4. Test your implementation thoroughly
5. Move the completed task to `in_review/` folder

### For Reviewer Agents:
1. Call `/assign` endpoint to get role and task
2. Review the completed work in the `workspace/` directory
3. Check if all requirements are met
4. Provide a rating (1-100) and detailed feedback
5. Submit review via `/submit_review` endpoint

### Workspace Development Rules:
- **ONLY develop in `agent/workspace/` directory**
- **DO NOT modify files outside the workspace**
- **DO NOT touch the main project files**
- **Create all new files in the workspace**
- **Test your code in the workspace before submission**

## Quality Standards

- Code should be clean, well-documented, and tested
- Follow project coding standards and conventions
- Ensure all acceptance criteria are met
- Provide clear documentation for any new features

## File Organization

- Keep related files together
- Use meaningful names for new files
- Update documentation when adding new features
- Maintain backward compatibility when possible

---

*This entrypoint file provides context and instructions for AI agents working on this project.*
"""
    
    entrypoint_path = agent_folder / "entrypoint.md"
    entrypoint_path.write_text(entrypoint_content, encoding="utf-8")
    print(f"Created entrypoint.md: {entrypoint_path}")
    
    # Create a sample task
    sample_task_content = """title: Sample Task
description: This is a sample task to demonstrate the agent workflow
priority: medium
acceptance_criteria:
  - Task is completed according to specifications
  - Code is tested and documented
  - All requirements are met
review_checklist:
  - Code quality and style
  - Functionality testing
  - Documentation completeness
  - Performance considerations
"""
    
    sample_task_path = agent_folder / "tasks" / "sample_task.yml"
    sample_task_path.write_text(sample_task_content, encoding="utf-8")
    print(f"Created sample task: {sample_task_path}")
    
    print(f"\n✅ Agent folder structure created successfully!")
    print(f"📁 Agent folder: {agent_folder}")
    print(f"📄 Entrypoint: {entrypoint_path}")
    print(f"📋 Sample task: {sample_task_path}")
    
    return agent_folder

def main():
    """Main setup function"""
    if len(sys.argv) != 2:
        print("Usage: python setup_agent_folder.py <project_path>")
        print("Example: python setup_agent_folder.py /path/to/your/project")
        sys.exit(1)
    
    project_path = sys.argv[1]
    
    if not os.path.exists(project_path):
        print(f"Error: Project path does not exist: {project_path}")
        sys.exit(1)
    
    if not os.path.isdir(project_path):
        print(f"Error: Project path is not a directory: {project_path}")
        sys.exit(1)
    
    try:
        agent_folder = create_agent_folder_structure(project_path)
        print(f"\n🎉 Setup complete! You can now use the Agent Controller with this project.")
        print(f"📝 Next steps:")
        print(f"1. Run the Agent Controller: ./start_agent_controller.sh")
        print(f"2. Select this project folder: {project_path}")
        print(f"3. Start the server and begin using agents")
        
    except Exception as e:
        print(f"Error setting up agent folder: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
