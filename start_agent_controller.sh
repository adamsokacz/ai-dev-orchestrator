#!/bin/bash

echo "Starting Agent Controller with Integrated Ollama Support..."
echo

# Change to the agent controller directory
cd "$(dirname "$0")/agent_controller_gui_v1"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    if [ $? -ne 0 ]; then
        echo "Failed to create virtual environment"
        exit 1
    fi
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install requirements if needed
echo "Installing requirements..."
pip install -r requirements.txt

# Start the application
echo "Starting Agent Controller GUI..."
echo
echo "Instructions:"
echo "1. Select a project folder"
echo "2. Start the server"
echo "3. Click 'Start Ollama' to start Ollama and load models"
echo "4. Select a model from the dropdown"
echo "5. Click 'Start Swarm' to launch multiple agent windows"
echo
python -m app.main
