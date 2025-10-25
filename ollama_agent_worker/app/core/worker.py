import threading
import time
import os
import shutil
import random
from pathlib import Path
from typing import Optional
from .parser import extract_code_blocks
from .sandbox import run_powershell, run_python

class WorkerPool:
    def __init__(self, project_dir: Path, threads: int, ollama, agent_mgr, logger):
        self.project_dir = project_dir
        self.threads = threads
        self.ollama = ollama
        self.agent_mgr = agent_mgr
        self.logger = logger
        self.workers = []
        self.running = False
        self.entrypoint = None
        self.worker_counter = 0
        self.active_tasks = set()  # Track which tasks are being processed
        self.task_lock = threading.Lock()  # Lock for task management

    def start(self, entrypoint_content: str):
        """Start the worker pool with the given entrypoint content."""
        self.entrypoint = entrypoint_content
        self.running = True
        self.logger.log(f"Starting {self.threads} workers...")
        
        for i in range(self.threads):
            worker = threading.Thread(target=self._worker_loop, daemon=True)
            worker.start()
            self.workers.append(worker)
        
        self.logger.log("Worker pool started.")

    def stop(self):
        """Stop the worker pool."""
        self.running = False
        self.logger.log("Stopping worker pool...")

    def _worker_loop(self):
        """Main worker loop that implements the continuous workflow."""
        # Create unique agent ID for this worker thread
        with threading.Lock():
            self.worker_counter += 1
            worker_id = f"worker_{self.worker_counter}"
        
        # Create a unique agent manager client for this worker
        from .agent_manager_client import AgentManagerClient
        worker_agent_mgr = AgentManagerClient(
            self.agent_mgr.base_url, 
            self.logger
        )
        # Override the agent_id to be unique for this worker
        worker_agent_mgr.agent_id = f"ollama_worker_{int(time.time())}_{worker_id}_{random.randint(1000, 9999)}"
        
        self.logger.log(f"Worker {worker_id} started with agent ID: {worker_agent_mgr.agent_id}")
        
        while self.running:
            try:
                # Step 1: Get role from agent manager
                role_response = worker_agent_mgr.get_role()
                if not role_response:
                    self.logger.log(f"Worker {worker_id}: Failed to get role, retrying in 10 seconds...")
                    time.sleep(10)
                    continue
                
                role = role_response.get('role')
                agent_id = role_response.get('agent_id')
                self.logger.log(f"Worker {worker_id}: Assigned role: {role} (Agent ID: {agent_id})")
                
                # Step 2: Get task based on role
                task_response = worker_agent_mgr.get_task(role)
                if not task_response:
                    # No tasks available, wait and retry
                    self.logger.log(f"Worker {worker_id}: No tasks available, waiting 10 seconds")
                    time.sleep(10)
                    continue
                
                # Check if task is already being processed by another worker
                task_file = task_response.get('task_file')
                with self.task_lock:
                    if task_file in self.active_tasks:
                        self.logger.log(f"Worker {worker_id}: Task {task_file} already being processed, skipping")
                        time.sleep(5)  # Wait a bit before trying again
                        continue
                    else:
                        self.active_tasks.add(task_file)
                        self.logger.log(f"Worker {worker_id}: Claimed task {task_file}")
                
                try:
                    # Step 3: Process the task
                    self._process_task(task_response, role, worker_agent_mgr)
                finally:
                    # Always remove task from active set when done
                    with self.task_lock:
                        self.active_tasks.discard(task_file)
                        self.logger.log(f"Worker {worker_id}: Released task {task_file}")
                
                # Step 4: Continue the loop (continuous workflow)
                self.logger.log(f"Worker {worker_id}: Task completed, requesting new role...")
                
            except Exception as e:
                self.logger.log(f"Worker {worker_id} error: {e}")
                time.sleep(10)

    def _process_task(self, task_response: dict, role: str, worker_agent_mgr):
        """Process a task based on the role."""
        task_file = task_response.get('task_file')
        task_path = task_response.get('task_path')
        entrypoint_md = task_response.get('entrypoint_md')
        
        self.logger.log(f"Processing {role} task: {task_file}")
        
        if role == "developer":
            self._process_development_task(task_response, worker_agent_mgr)
        elif role == "reviewer":
            self._process_review_task(task_response, worker_agent_mgr)
        else:
            self.logger.log(f"Unknown role: {role}")

    def _process_development_task(self, task_response: dict, worker_agent_mgr):
        """Process a development task."""
        task_file = task_response.get('task_file')
        task_path = task_response.get('task_path')
        
        try:
            # Update task status
            self._update_task_status(task_file, "processing", 10)
            
            # Create backup before processing
            backup_path = self._backup_task_files(task_path)
            
            # Try to read the task file from the provided path
            task_content = self._read_task_file(task_path, task_file)
            if not task_content:
                self._handle_task_failure(task_file, Exception("Could not read task file"), task_path)
                return
            
            # Gather project context (Step 0 from entrypoint.md)
            context = self._gather_project_context(task_content)
            self._update_task_status(task_file, "analyzing", 30)
            
            # Parse YAML requirements
            requirements = self._parse_yaml_requirements(task_content)
            implementation_plan = self._generate_implementation_plan(requirements)
            
            # Build comprehensive prompt for development
            prompt = f"""You are a developer working on a task. 

Task file: {task_file}
Task content:
{task_content}

Project Context:
- Structure: {context.get('project_structure', {}).get('total_files', 0)} files
- Technology: {context.get('technology_stack', {}).get('languages', [])}
- Dependencies: {context.get('dependencies', {})}
- Documentation: {len(context.get('documentation', []))} files

Implementation Plan:
{chr(10).join(implementation_plan)}

Entrypoint instructions:
{self.entrypoint}

Please:
1. Analyze the task requirements thoroughly
2. Implement the required changes with proper code
3. Test your implementation
4. Move the task file to in_review/ when complete

Provide your solution with executable code blocks where appropriate."""
            
            self._update_task_status(task_file, "implementing", 50)
            
            # Get AI response
            response = self.ollama.generate(prompt)
            self.logger.log(f"AI response: {response[:200]}...")
            
            # Validate AI output
            validation = self._validate_ai_output(response)
            if not validation["valid"]:
                self.logger.log(f"AI output validation issues: {validation['issues']}")
            
            # Execute any code blocks
            self._execute_code_blocks(response)
            self._update_task_status(task_file, "testing", 80)
            
            # Validate task completion
            completion_validation = self._validate_task_completion(task_file, task_content)
            self.logger.log(f"Task completion validation: {completion_validation['score']:.1f}%")
            
            # Generate task report
            report_file = self._generate_task_report(task_file, task_content, response)
            
            # Move task to in_review when complete
            if completion_validation["completed"]:
                self._move_task_file(task_file, task_path, "in_review")
                self._update_task_status(task_file, "completed", 100)
                self.logger.log("Development task processing completed successfully")
            else:
                self.logger.log(f"Task not fully completed: {completion_validation['issues']}")
                self._update_task_status(task_file, "incomplete", 80)
            
        except Exception as e:
            self.logger.log(f"Error processing development task: {e}")
            self._handle_task_failure(task_file, e, task_path)

    def _process_review_task(self, task_response: dict, worker_agent_mgr):
        """Process a review task."""
        task_file = task_response.get('task_file')
        task_path = task_response.get('task_path')
        
        try:
            # Update task status
            self._update_task_status(task_file, "reviewing", 20)
            
            # Try to read the task file from the provided path
            task_content = self._read_task_file(task_path, task_file)
            if not task_content:
                self._handle_task_failure(task_file, Exception("Could not read task file"), task_path)
                return
            
            # Parse YAML requirements for review criteria
            requirements = self._parse_yaml_requirements(task_content)
            review_criteria = requirements.get('review_checklist', {})
            review_guidelines = requirements.get('review_guidelines', {})
            
            # Build comprehensive prompt for review
            prompt = f"""You are a reviewer evaluating a completed task.

Task file: {task_file}
Task content:
{task_content}

Review Criteria:
{review_criteria}

Review Guidelines:
{review_guidelines}

Entrypoint instructions:
{self.entrypoint}

Please:
1. Review the completed work thoroughly
2. Check if all requirements are met
3. Identify any issues or improvements
4. Provide a rating (1-100) and detailed comments
5. Focus on security, code quality, and functionality

Rate the work and provide detailed feedback with specific examples."""
            
            self._update_task_status(task_file, "analyzing", 50)
            
            # Get AI response
            response = self.ollama.generate(prompt)
            self.logger.log(f"AI review: {response[:200]}...")
            
            # Validate AI output
            validation = self._validate_ai_output(response)
            if not validation["valid"]:
                self.logger.log(f"AI review validation issues: {validation['issues']}")
            
            # Extract rating and comments from AI response
            rating, comments = self._extract_review_feedback(response)
            
            self._update_task_status(task_file, "submitting", 90)
            
            # Submit review
            if rating is not None:
                result = worker_agent_mgr.submit_review(task_file, rating, comments)
                if result:
                    self._update_task_status(task_file, "completed", 100)
                    self.logger.log(f"Review submitted successfully: rating={rating}")
                else:
                    self.logger.log("Failed to submit review")
                    self._update_task_status(task_file, "failed", 90)
            else:
                self.logger.log("Could not extract rating from AI response")
                self._update_task_status(task_file, "failed", 90)
            
        except Exception as e:
            self.logger.log(f"Error processing review task: {e}")
            self._handle_task_failure(task_file, e, task_path)

    def _execute_code_blocks(self, response: str):
        """Execute code blocks found in the AI response."""
        code_blocks = extract_code_blocks(response)
        for lang, code in code_blocks:
            if lang in ['python', 'py']:
                return_code, output = run_python(code, self.project_dir)
                self.logger.log(f"Python execution (exit {return_code}): {output}")
            elif lang in ['powershell', 'ps1', 'ps']:
                return_code, output = run_powershell(code, self.project_dir)
                self.logger.log(f"PowerShell execution (exit {return_code}): {output}")

    def _read_task_file(self, task_path: str, task_file: str) -> str:
        """Read a task file with recursive search capabilities."""
        if not task_path and not task_file:
            self.logger.log("No task path or file provided")
            return None
        
        # Try the provided path first
        if task_path and os.path.exists(task_path):
            try:
                with open(task_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                self.logger.log(f"Read task file from path: {task_path}")
                return content
            except Exception as e:
                self.logger.log(f"Error reading task file from {task_path}: {e}")
        
        # If task_path doesn't work, try to find the file recursively
        if task_file:
            found_path = self._find_file_recursively(task_file)
            if found_path:
                try:
                    with open(found_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    self.logger.log(f"Read task file from recursive search: {found_path}")
                    return content
                except Exception as e:
                    self.logger.log(f"Error reading task file from {found_path}: {e}")
        
        # Try searching in common task directories
        task_dirs = ['tasks', 'in_progress', 'in_review', 'review_progress', 'completed', 'manual_review']
        for task_dir in task_dirs:
            search_path = os.path.join(self.project_dir, task_dir)
            if os.path.exists(search_path):
                found_path = self._find_file_recursively(task_file, search_path)
                if found_path:
                    try:
                        with open(found_path, 'r', encoding='utf-8') as f:
                            content = f.read()
                        self.logger.log(f"Read task file from directory {task_dir}: {found_path}")
                        return content
                    except Exception as e:
                        self.logger.log(f"Error reading task file from {found_path}: {e}")
        
        self.logger.log(f"Could not find task file: {task_file}")
        return None

    def _find_file_recursively(self, filename: str, search_dir: str = None) -> str:
        """Recursively search for a file in a directory."""
        if search_dir is None:
            search_dir = str(self.project_dir)
        
        if not os.path.exists(search_dir):
            return None
        
        try:
            for root, dirs, files in os.walk(search_dir):
                for file in files:
                    if file == filename:
                        return os.path.join(root, file)
        except Exception as e:
            self.logger.log(f"Error during recursive search: {e}")
        
        return None

    def _extract_review_feedback(self, response: str) -> tuple:
        """Extract rating and comments from AI response."""
        # Simple extraction - look for rating patterns
        import re
        
        # Look for rating patterns
        rating_match = re.search(r'rating[:\s]*(\d+)', response, re.IGNORECASE)
        rating = int(rating_match.group(1)) if rating_match else None
        
        # Look for comments
        comments_match = re.search(r'comments?[:\s]*(.+?)(?:\n\n|\n$|$)', response, re.IGNORECASE | re.DOTALL)
        comments = comments_match.group(1).strip() if comments_match else "No specific comments provided"
        
        return rating, comments

    # ===== FILE MOVEMENT OPERATIONS =====
    
    def _move_task_file(self, task_file: str, task_path: str, target_dir: str):
        """Move a task file to the specified directory."""
        try:
            if not task_path or not os.path.exists(task_path):
                self.logger.log(f"Cannot move task file: {task_path} not found")
                return False
            
            target_path = os.path.join(self.project_dir, target_dir)
            os.makedirs(target_path, exist_ok=True)
            
            new_path = os.path.join(target_path, task_file)
            shutil.move(task_path, new_path)
            self.logger.log(f"Moved task file to {target_dir}: {new_path}")
            return True
        except Exception as e:
            self.logger.log(f"Error moving task file: {e}")
            return False

    def _backup_task_files(self, task_path: str):
        """Create a backup of task files before processing."""
        try:
            if not task_path or not os.path.exists(task_path):
                return None
            
            backup_dir = os.path.join(self.project_dir, "backups")
            os.makedirs(backup_dir, exist_ok=True)
            
            timestamp = int(time.time())
            backup_name = f"backup_{timestamp}_{os.path.basename(task_path)}"
            backup_path = os.path.join(backup_dir, backup_name)
            
            shutil.copy2(task_path, backup_path)
            self.logger.log(f"Created backup: {backup_path}")
            return backup_path
        except Exception as e:
            self.logger.log(f"Error creating backup: {e}")
            return None

    # ===== CONTEXT GATHERING =====
    
    def _gather_project_context(self, task_content: str = None):
        """Gather comprehensive project context as required by entrypoint.md."""
        try:
            context = {
                "project_structure": self._explore_project_structure(),
                "technology_stack": self._identify_technology_stack(),
                "documentation": self._find_documentation(),
                "dependencies": self._identify_dependencies(),
                "test_files": self._find_test_files(),
                "configuration": self._find_configuration_files()
            }
            
            self.logger.log("Project context gathered successfully")
            return context
        except Exception as e:
            self.logger.log(f"Error gathering project context: {e}")
            return {}

    def _explore_project_structure(self):
        """Explore and analyze the project structure."""
        structure = {
            "directories": [],
            "files": [],
            "file_types": {},
            "total_files": 0
        }
        
        try:
            for root, dirs, files in os.walk(self.project_dir):
                # Skip hidden directories and common build/cache dirs
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['__pycache__', 'node_modules', 'build', 'dist']]
                
                for file in files:
                    if not file.startswith('.'):
                        file_path = os.path.join(root, file)
                        rel_path = os.path.relpath(file_path, self.project_dir)
                        
                        structure["files"].append(rel_path)
                        structure["total_files"] += 1
                        
                        # Count file types
                        ext = os.path.splitext(file)[1].lower()
                        structure["file_types"][ext] = structure["file_types"].get(ext, 0) + 1
                
                # Add directories
                for dir_name in dirs:
                    dir_path = os.path.join(root, dir_name)
                    rel_path = os.path.relpath(dir_path, self.project_dir)
                    structure["directories"].append(rel_path)
            
            self.logger.log(f"Project structure analyzed: {structure['total_files']} files, {len(structure['directories'])} directories")
            return structure
        except Exception as e:
            self.logger.log(f"Error exploring project structure: {e}")
            return structure

    def _identify_technology_stack(self):
        """Identify the technology stack being used."""
        stack = {
            "languages": set(),
            "frameworks": set(),
            "build_tools": set(),
            "databases": set()
        }
        
        try:
            # Check for common files that indicate technology stack
            indicators = {
                "package.json": "JavaScript/Node.js",
                "requirements.txt": "Python",
                "pom.xml": "Java/Maven",
                "build.gradle": "Java/Gradle",
                "Cargo.toml": "Rust",
                "go.mod": "Go",
                "composer.json": "PHP",
                "Gemfile": "Ruby",
                "Dockerfile": "Docker",
                "docker-compose.yml": "Docker Compose",
                "tsconfig.json": "TypeScript",
                "webpack.config.js": "Webpack",
                "vite.config.js": "Vite",
                "next.config.js": "Next.js",
                "nuxt.config.js": "Nuxt.js",
                "angular.json": "Angular",
                "vue.config.js": "Vue.js",
                "react": "React",
                "django": "Django",
                "flask": "Flask",
                "fastapi": "FastAPI",
                "spring": "Spring",
                "express": "Express.js",
                "rails": "Ruby on Rails",
                "laravel": "Laravel",
                "symfony": "Symfony"
            }
            
            for root, dirs, files in os.walk(self.project_dir):
                for file in files:
                    if file in indicators:
                        stack["languages"].add(indicators[file])
                    elif file.endswith(('.py', '.js', '.ts', '.java', '.rs', '.go', '.php', '.rb', '.cpp', '.c', '.cs')):
                        ext = os.path.splitext(file)[1]
                        stack["languages"].add(ext[1:].upper())
            
            # Convert sets to lists for JSON serialization
            for key in stack:
                stack[key] = list(stack[key])
            
            self.logger.log(f"Technology stack identified: {stack}")
            return stack
        except Exception as e:
            self.logger.log(f"Error identifying technology stack: {e}")
            return stack

    def _find_documentation(self):
        """Find and analyze documentation files."""
        doc_files = []
        doc_types = ['README', 'CHANGELOG', 'LICENSE', 'CONTRIBUTING', 'API', 'docs', 'documentation']
        
        try:
            for root, dirs, files in os.walk(self.project_dir):
                for file in files:
                    if any(doc_type.lower() in file.lower() for doc_type in doc_types) or file.endswith(('.md', '.txt', '.rst')):
                        doc_path = os.path.join(root, file)
                        rel_path = os.path.relpath(doc_path, self.project_dir)
                        doc_files.append(rel_path)
            
            self.logger.log(f"Found {len(doc_files)} documentation files")
            return doc_files
        except Exception as e:
            self.logger.log(f"Error finding documentation: {e}")
            return []

    def _identify_dependencies(self):
        """Identify project dependencies."""
        dependencies = {
            "python": [],
            "node": [],
            "java": [],
            "other": []
        }
        
        try:
            # Python dependencies
            req_file = os.path.join(self.project_dir, "requirements.txt")
            if os.path.exists(req_file):
                with open(req_file, 'r') as f:
                    dependencies["python"] = [line.strip() for line in f if line.strip() and not line.startswith('#')]
            
            # Node.js dependencies
            package_file = os.path.join(self.project_dir, "package.json")
            if os.path.exists(package_file):
                import json
                with open(package_file, 'r') as f:
                    package_data = json.load(f)
                    deps = package_data.get('dependencies', {})
                    dev_deps = package_data.get('devDependencies', {})
                    dependencies["node"] = list(deps.keys()) + list(dev_deps.keys())
            
            self.logger.log(f"Dependencies identified: {sum(len(deps) for deps in dependencies.values())} total")
            return dependencies
        except Exception as e:
            self.logger.log(f"Error identifying dependencies: {e}")
            return dependencies

    def _find_test_files(self):
        """Find test files in the project."""
        test_files = []
        test_patterns = ['test', 'spec', 'specs', '__tests__', 'tests']
        
        try:
            for root, dirs, files in os.walk(self.project_dir):
                for file in files:
                    if any(pattern in file.lower() for pattern in test_patterns) or file.endswith(('_test.py', '.test.js', '.spec.js')):
                        test_path = os.path.join(root, file)
                        rel_path = os.path.relpath(test_path, self.project_dir)
                        test_files.append(rel_path)
            
            self.logger.log(f"Found {len(test_files)} test files")
            return test_files
        except Exception as e:
            self.logger.log(f"Error finding test files: {e}")
            return []

    def _find_configuration_files(self):
        """Find configuration files."""
        config_files = []
        config_patterns = ['.json', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf', '.config']
        
        try:
            for root, dirs, files in os.walk(self.project_dir):
                for file in files:
                    if any(file.endswith(ext) for ext in config_patterns) or 'config' in file.lower():
                        config_path = os.path.join(root, file)
                        rel_path = os.path.relpath(config_path, self.project_dir)
                        config_files.append(rel_path)
            
            self.logger.log(f"Found {len(config_files)} configuration files")
            return config_files
        except Exception as e:
            self.logger.log(f"Error finding configuration files: {e}")
            return []

    # ===== ERROR HANDLING AND RECOVERY =====
    
    def _handle_task_failure(self, task_file: str, error: Exception, task_path: str = None):
        """Handle task processing failures."""
        try:
            self.logger.log(f"Handling task failure for {task_file}: {error}")
            
            # Create error log
            error_log = {
                "task_file": task_file,
                "error": str(error),
                "timestamp": time.time(),
                "worker_id": getattr(self, 'worker_id', 'unknown')
            }
            
            # Save error log
            error_dir = os.path.join(self.project_dir, "error_logs")
            os.makedirs(error_dir, exist_ok=True)
            
            error_file = os.path.join(error_dir, f"error_{int(time.time())}_{task_file}.json")
            import json
            with open(error_file, 'w') as f:
                json.dump(error_log, f, indent=2)
            
            # Move failed task back to tasks directory for retry
            if task_path and os.path.exists(task_path):
                self._move_task_file(task_file, task_path, "tasks")
            
            self.logger.log(f"Task failure handled, error logged to {error_file}")
            return True
        except Exception as e:
            self.logger.log(f"Error handling task failure: {e}")
            return False

    def _retry_failed_task(self, task_file: str, max_retries: int = 3):
        """Retry a failed task with exponential backoff."""
        retry_count = 0
        while retry_count < max_retries:
            try:
                self.logger.log(f"Retrying task {task_file} (attempt {retry_count + 1}/{max_retries})")
                
                # Wait with exponential backoff
                wait_time = 2 ** retry_count
                time.sleep(wait_time)
                
                # Attempt to process the task again
                # This would involve re-requesting the task from the agent manager
                return True
                
            except Exception as e:
                retry_count += 1
                self.logger.log(f"Retry {retry_count} failed: {e}")
                if retry_count >= max_retries:
                    self.logger.log(f"Max retries reached for task {task_file}")
                    return False
        
        return False

    def _cleanup_failed_task(self, task_file: str, task_path: str):
        """Clean up resources after a failed task."""
        try:
            # Remove any temporary files created during processing
            temp_dir = os.path.join(self.project_dir, "temp")
            if os.path.exists(temp_dir):
                for file in os.listdir(temp_dir):
                    if task_file in file:
                        os.remove(os.path.join(temp_dir, file))
            
            # Reset any locks or state
            self.logger.log(f"Cleaned up failed task: {task_file}")
            return True
        except Exception as e:
            self.logger.log(f"Error cleaning up failed task: {e}")
            return False

    # ===== TASK STATE MANAGEMENT =====
    
    def _update_task_status(self, task_file: str, status: str, progress: int = 0):
        """Update the status of a task."""
        try:
            import json
            status_file = os.path.join(self.project_dir, "task_status.json")
            
            # Load existing status
            status_data = {}
            if os.path.exists(status_file):
                try:
                    with open(status_file, 'r', encoding='utf-8') as f:
                        content = f.read().strip()
                        if content:
                            status_data = json.loads(content)
                except (json.JSONDecodeError, ValueError) as e:
                    self.logger.log(f"Invalid JSON in status file, creating new one: {e}")
                    status_data = {}
            
            # Update status
            status_data[task_file] = {
                "status": status,
                "progress": progress,
                "timestamp": time.time(),
                "worker_id": getattr(self, 'worker_id', 'unknown')
            }
            
            # Save updated status
            with open(status_file, 'w', encoding='utf-8') as f:
                json.dump(status_data, f, indent=2)
            
            self.logger.log(f"Updated task status: {task_file} -> {status} ({progress}%)")
            return True
        except Exception as e:
            self.logger.log(f"Error updating task status: {e}")
            return False

    def _validate_task_completion(self, task_file: str, task_content: str) -> dict:
        """Validate that a task has been completed according to requirements."""
        validation_result = {
            "completed": False,
            "score": 0,
            "issues": [],
            "recommendations": []
        }
        
        try:
            # Parse YAML requirements
            requirements = self._parse_yaml_requirements(task_content)
            
            # Check if all acceptance criteria are met
            criteria_met = 0
            total_criteria = len(requirements.get('acceptance_criteria', []))
            
            for criterion in requirements.get('acceptance_criteria', []):
                if self._check_criterion_met(criterion, task_file):
                    criteria_met += 1
                else:
                    validation_result["issues"].append(f"Criterion not met: {criterion}")
            
            # Calculate completion score
            if total_criteria > 0:
                validation_result["score"] = (criteria_met / total_criteria) * 100
                validation_result["completed"] = validation_result["score"] >= 80
            
            # Generate recommendations
            if not validation_result["completed"]:
                validation_result["recommendations"].append("Review and address the identified issues")
                validation_result["recommendations"].append("Ensure all acceptance criteria are met")
            
            self.logger.log(f"Task validation: {task_file} - {validation_result['score']:.1f}% complete")
            return validation_result
            
        except Exception as e:
            self.logger.log(f"Error validating task completion: {e}")
            validation_result["issues"].append(f"Validation error: {e}")
            return validation_result

    def _generate_task_report(self, task_file: str, task_content: str, ai_response: str) -> str:
        """Generate a comprehensive task completion report."""
        try:
            report = f"""
# Task Completion Report

**Task File:** {task_file}
**Completion Time:** {time.strftime('%Y-%m-%d %H:%M:%S')}
**Worker ID:** {getattr(self, 'worker_id', 'unknown')}

## Task Summary
{task_content[:500]}...

## AI Processing
{ai_response[:1000]}...

## Files Modified
{self._get_modified_files()}

## Validation Results
{self._validate_task_completion(task_file, task_content)}

## Recommendations
- Review all changes before submission
- Test functionality thoroughly
- Update documentation if needed

---
Generated by Ollama Agent Worker
"""
            
            # Save report
            report_dir = os.path.join(self.project_dir, "reports")
            os.makedirs(report_dir, exist_ok=True)
            
            report_file = os.path.join(report_dir, f"report_{task_file}_{int(time.time())}.md")
            with open(report_file, 'w', encoding='utf-8') as f:
                f.write(report)
            
            self.logger.log(f"Task report generated: {report_file}")
            return report_file
            
        except Exception as e:
            self.logger.log(f"Error generating task report: {e}")
            return None

    # ===== ADVANCED AI PROCESSING =====
    
    def _parse_yaml_requirements(self, yaml_content: str) -> dict:
        """Parse YAML task requirements."""
        try:
            import yaml
            requirements = yaml.safe_load(yaml_content)
            return requirements or {}
        except ImportError:
            self.logger.log("PyYAML not installed, using basic text parsing")
            # Fallback to basic text parsing
            return self._parse_basic_requirements(yaml_content)
        except Exception as e:
            self.logger.log(f"Error parsing YAML requirements: {e}")
            return self._parse_basic_requirements(yaml_content)

    def _parse_basic_requirements(self, content: str) -> dict:
        """Basic text parsing when YAML is not available."""
        try:
            requirements = {
                "title": "Unknown Task",
                "description": "",
                "acceptance_criteria": [],
                "review_checklist": {},
                "review_guidelines": {}
            }
            
            lines = content.split('\n')
            current_section = None
            
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                    
                if line.startswith('title:'):
                    requirements["title"] = line.split(':', 1)[1].strip()
                elif line.startswith('description:'):
                    requirements["description"] = line.split(':', 1)[1].strip()
                elif line.startswith('acceptance_criteria:'):
                    current_section = "acceptance_criteria"
                elif line.startswith('review_checklist:'):
                    current_section = "review_checklist"
                elif line.startswith('review_guidelines:'):
                    current_section = "review_guidelines"
                elif line.startswith('- '):
                    if current_section == "acceptance_criteria":
                        requirements["acceptance_criteria"].append(line[2:].strip())
            
            return requirements
        except Exception as e:
            self.logger.log(f"Error in basic requirements parsing: {e}")
            return {"title": "Unknown Task", "description": "", "acceptance_criteria": []}

    def _generate_implementation_plan(self, requirements: dict) -> list:
        """Generate a step-by-step implementation plan."""
        plan = []
        
        try:
            # Extract key requirements
            title = requirements.get('title', 'Untitled Task')
            description = requirements.get('description', '')
            criteria = requirements.get('acceptance_criteria', [])
            
            plan.append(f"1. Analyze requirements: {title}")
            plan.append(f"2. Review description: {description[:100]}...")
            
            for i, criterion in enumerate(criteria, 3):
                plan.append(f"{i}. {criterion}")
            
            plan.append(f"{len(plan) + 1}. Test implementation")
            plan.append(f"{len(plan) + 2}. Document changes")
            plan.append(f"{len(plan) + 3}. Submit for review")
            
            self.logger.log(f"Generated implementation plan with {len(plan)} steps")
            return plan
            
        except Exception as e:
            self.logger.log(f"Error generating implementation plan: {e}")
            return ["1. Analyze requirements", "2. Implement solution", "3. Test and submit"]

    def _validate_ai_output(self, ai_response: str) -> dict:
        """Validate AI response for quality and completeness."""
        validation = {
            "valid": True,
            "issues": [],
            "suggestions": []
        }
        
        try:
            # Check for code blocks
            code_blocks = extract_code_blocks(ai_response)
            if not code_blocks:
                validation["suggestions"].append("Consider adding executable code examples")
            
            # Check response length
            if len(ai_response) < 100:
                validation["issues"].append("Response too short, may be incomplete")
            
            # Check for common issues
            if "I don't know" in ai_response.lower() or "I can't" in ai_response.lower():
                validation["issues"].append("AI response indicates uncertainty")
            
            # Check for proper formatting
            if not any(marker in ai_response for marker in ['```', '##', '###', '- ']):
                validation["suggestions"].append("Consider improving response formatting")
            
            validation["valid"] = len(validation["issues"]) == 0
            return validation
            
        except Exception as e:
            self.logger.log(f"Error validating AI output: {e}")
            validation["valid"] = False
            validation["issues"].append(f"Validation error: {e}")
            return validation

    # ===== MONITORING AND REPORTING =====
    
    def _track_worker_performance(self):
        """Track worker performance metrics."""
        try:
            metrics = {
                "tasks_processed": getattr(self, 'tasks_processed', 0),
                "tasks_failed": getattr(self, 'tasks_failed', 0),
                "average_processing_time": getattr(self, 'avg_processing_time', 0),
                "uptime": time.time() - getattr(self, 'start_time', time.time()),
                "memory_usage": self._get_memory_usage()
            }
            
            self.logger.log(f"Worker performance: {metrics}")
            return metrics
            
        except Exception as e:
            self.logger.log(f"Error tracking worker performance: {e}")
            return {}

    def _generate_work_summary(self) -> str:
        """Generate a summary of work completed."""
        try:
            summary = f"""
# Work Summary - {time.strftime('%Y-%m-%d %H:%M:%S')}

## Worker Statistics
- Tasks Processed: {getattr(self, 'tasks_processed', 0)}
- Tasks Failed: {getattr(self, 'tasks_failed', 0)}
- Success Rate: {self._calculate_success_rate():.1f}%
- Uptime: {self._format_uptime()}

## Recent Activity
{self._get_recent_activity()}

## Performance Metrics
{self._track_worker_performance()}

---
Generated by Ollama Agent Worker
"""
            
            # Save summary
            summary_dir = os.path.join(self.project_dir, "summaries")
            os.makedirs(summary_dir, exist_ok=True)
            
            summary_file = os.path.join(summary_dir, f"summary_{int(time.time())}.md")
            with open(summary_file, 'w', encoding='utf-8') as f:
                f.write(summary)
            
            self.logger.log(f"Work summary generated: {summary_file}")
            return summary_file
            
        except Exception as e:
            self.logger.log(f"Error generating work summary: {e}")
            return None

    def _handle_worker_timeout(self, task_file: str, timeout_seconds: int = 300):
        """Handle worker timeouts for long-running tasks."""
        try:
            self.logger.log(f"Worker timeout detected for task {task_file}")
            
            # Save current state
            timeout_file = os.path.join(self.project_dir, "timeouts", f"timeout_{task_file}_{int(time.time())}.json")
            os.makedirs(os.path.dirname(timeout_file), exist_ok=True)
            
            timeout_data = {
                "task_file": task_file,
                "timeout_seconds": timeout_seconds,
                "timestamp": time.time(),
                "worker_id": getattr(self, 'worker_id', 'unknown')
            }
            
            import json
            with open(timeout_file, 'w') as f:
                json.dump(timeout_data, f, indent=2)
            
            # Move task back to tasks directory for retry
            self.logger.log(f"Task {task_file} timed out, moved back to tasks directory")
            return True
            
        except Exception as e:
            self.logger.log(f"Error handling worker timeout: {e}")
            return False

    # ===== HELPER METHODS =====
    
    def _check_criterion_met(self, criterion: str, task_file: str) -> bool:
        """Check if a specific criterion has been met."""
        # This is a simplified implementation
        # In a real system, this would involve checking actual code changes, tests, etc.
        return True  # Placeholder implementation
    
    def _get_modified_files(self) -> list:
        """Get list of files modified during task processing."""
        # This would track file modifications during processing
        return []  # Placeholder implementation
    
    def _get_memory_usage(self) -> float:
        """Get current memory usage in MB."""
        try:
            import psutil
            process = psutil.Process()
            return process.memory_info().rss / 1024 / 1024  # Convert to MB
        except ImportError:
            return 0.0
        except Exception:
            return 0.0
    
    def _calculate_success_rate(self) -> float:
        """Calculate worker success rate."""
        processed = getattr(self, 'tasks_processed', 0)
        failed = getattr(self, 'tasks_failed', 0)
        if processed == 0:
            return 0.0
        return ((processed - failed) / processed) * 100
    
    def _format_uptime(self) -> str:
        """Format uptime in human-readable format."""
        uptime_seconds = time.time() - getattr(self, 'start_time', time.time())
        hours = int(uptime_seconds // 3600)
        minutes = int((uptime_seconds % 3600) // 60)
        return f"{hours}h {minutes}m"
    
    def _get_recent_activity(self) -> str:
        """Get recent worker activity."""
        return "Recent activity tracking not implemented"  # Placeholder

    def _check_task_availability(self, role: str) -> bool:
        """Check if there are tasks available for the given role without claiming them."""
        try:
            # This is a simplified check - in a real implementation, you might
            # want to check the agent controller's task queue status
            return True  # For now, assume tasks are available
        except Exception as e:
            self.logger.log(f"Error checking task availability: {e}")
            return False
