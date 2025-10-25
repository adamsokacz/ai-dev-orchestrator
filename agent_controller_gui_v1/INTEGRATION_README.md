# Agent Controller GUI with Integrated Worker Agents

This application combines the Agent Controller GUI with the Ollama Agent Worker functionality, allowing you to spawn individual agent windows from the main controller interface.

## Features

- **Main Controller Window**: Manages the server and displays active agents
- **Spawn Agent Button**: Creates new agent worker windows
- **Individual Agent Windows**: Each window represents a worker agent with:
  - Real-time status display (role, task, progress)
  - Live logging
  - Start/stop controls
  - Automatic cleanup when closed

## Setup

1. **Install Dependencies**:
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Prepare Project Structure**:
   - Ensure you have a project folder with the required structure
   - The project should contain a `templates/entrypoint.md` file
   - Task files should be in the `tasks/` directory

## Usage

1. **Start the Application**:
   ```bash
   source venv/bin/activate
   python -m app.main
   ```

2. **Configure the Server**:
   - Click "Select folder" to choose your project directory
   - Click "Run server" to start the agent controller server
   - The "Spawn Agent" button will become enabled

3. **Spawn Agent Workers**:
   - Click "Spawn Agent" to create a new agent window
   - Each window represents an independent worker agent
   - Agents will automatically connect to the server and start working

4. **Monitor Agent Status**:
   - Each agent window shows:
     - Current status (Initializing, Running, Stopped, Error)
     - Assigned role (Developer/Reviewer)
     - Current task being processed
     - Agent ID
     - Progress bar
     - Live log output

5. **Close Agent Windows**:
   - Click the X button to close an agent window
   - The worker thread will be automatically stopped
   - Resources will be cleaned up

## Architecture

### Main Components

- **MainWindow** (`app/ui/main_window.py`): Main controller interface
- **AgentWindow** (`app/ui/agent_window.py`): Individual agent worker interface
- **Core Modules** (`app/core/`): Worker functionality copied from ollama_agent_worker
  - `logger.py`: Logging functionality
  - `agent_manager_client.py`: Communication with agent controller
  - `ollama_client.py`: Ollama API integration
  - `worker.py`: Worker pool management

### Threading Model

- Each agent window runs in its own thread
- Worker threads are daemon threads (automatically cleaned up)
- Proper cleanup when windows are closed
- Thread-safe communication between GUI and workers

## Integration Details

The integration works by:

1. **Copying Core Components**: Worker functionality from `ollama_agent_worker` is copied to `agent_controller_gui_v1/app/core/`
2. **Agent Window Class**: New `AgentWindow` class that combines GUI with worker functionality
3. **Thread Management**: Each agent window manages its own worker thread
4. **State Synchronization**: Real-time updates between worker state and GUI display
5. **Cleanup Handling**: Proper thread cleanup when windows are closed

## Troubleshooting

- **Import Errors**: Ensure all dependencies are installed in the virtual environment
- **Server Connection**: Make sure the agent controller server is running before spawning agents
- **Ollama Connection**: Ensure Ollama is running and accessible at `http://localhost:11434`
- **Project Structure**: Verify the project folder has the correct structure with `templates/entrypoint.md`

## Testing

Run the integration test to verify everything is working:

```bash
source venv/bin/activate
python test_integration.py
```

This will test all imports and basic functionality without requiring a full server setup.
