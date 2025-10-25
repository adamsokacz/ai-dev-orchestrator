
# Agent Entrypoint

## IMPORTANT: Create a Unique Agent ID

**Each agent MUST create a unique identifier for themselves.** Use a combination of:
- Your function/purpose (e.g., "dev", "reviewer", "coder", "qa")
- A unique suffix (timestamp, random number, or descriptive identifier)
- Examples: `dev_001`, `reviewer_20241201_001`, `coder_abc123`, `qa_agent_1`

## CONTINUOUS WORKFLOW LOOP

**CRITICAL: After completing any task, you MUST re-read and re-execute these instructions to get your next task. This creates a continuous workflow loop.**

### Step 0: Gather Application Context (FIRST TIME ONLY)

**Before starting work, you MUST gather context about the application:**

1. **Read the task file** you're assigned to understand the requirements
2. **Examine the codebase** to understand the project structure and existing code
3. **Review any documentation** in the project (README, docs, comments)
4. **Understand the technology stack** being used
5. **Identify dependencies** and relationships between components
6. **Note any existing patterns** or conventions in the codebase

**Context Gathering Commands:**
```bash
# Explore the project structure
ls -la
find . -name "*.md" -o -name "README*" -o -name "*.txt" | head -10

# Read key documentation files
cat README.md 2>/dev/null || echo "No README found"
cat package.json 2>/dev/null || echo "No package.json found"
cat requirements.txt 2>/dev/null || echo "No requirements.txt found"
cat pom.xml 2>/dev/null || echo "No pom.xml found"
cat Cargo.toml 2>/dev/null || echo "No Cargo.toml found"

# Understand the codebase structure
find . -type f -name "*.py" -o -name "*.js" -o -name "*.ts" -o -name "*.java" -o -name "*.rs" -o -name "*.go" | head -20

# Check for configuration files
find . -name "*.json" -o -name "*.yaml" -o -name "*.yml" -o -name "*.toml" -o -name "*.ini" | head -10

# Look for test files
find . -name "*test*" -o -name "*spec*" | head -10
```

**Context Questions to Answer:**
- What type of application is this? (web app, CLI tool, library, etc.)
- What programming language(s) are used?
- What frameworks or libraries are being used?
- What is the project's purpose and main functionality?
- How is the code organized? (file structure, modules, etc.)
- Are there any existing tests? What testing framework?
- What are the coding conventions and patterns used?
- Are there any specific requirements or constraints mentioned?

### Step 1: Get Assignment (Role + Task) with your unique ID
```bash
curl -s -X POST http://127.0.0.1:3000/assign -H "Content-Type: application/json" -d '{ "agent_id": "YOUR_UNIQUE_ID_HERE" }'
```

### Step 2: Execute your assigned role

**If `role == developer`:**
```bash
# You will receive both role and task in the /assign response
# 1. Work on the task according to the YAML requirements
# 2. **IMPORTANT: Only develop code in the workspace/ directory**
#    - All new files, modifications, and development work must be done in agent/workspace/
#    - Do not modify files outside the workspace directory
#    - Keep the main project files untouched
# 3. Test your implementation thoroughly
# 4. Move the YAML file from in_progress/ to in_review/ when complete
# 5. Go back to Step 1 to get your next role/task
```

**If `role == reviewer`:**
```bash
# You will receive both role and task in the /assign response
# 1. Review the completed work in the workspace/ directory
# 2. Check if all requirements are met
# 3. Provide a rating (1-100) and detailed feedback
# 4. Submit your review:
curl -s -X POST http://127.0.0.1:3000/submit_review -H "Content-Type: application/json" -d '{
  "agent_id": "YOUR_UNIQUE_ID_HERE",
  "task_file": "task_example.yml",
  "rating": 88,
  "comments": "Missing tests for edge cases"
}'
# 5. Go back to Step 1 to get your next role/task
```

### Workspace Development Rules:
- **ONLY develop in `agent/workspace/` directory**
- **DO NOT modify files outside the workspace**
- **DO NOT touch the main project files**
- **Create all new files in the workspace**
- **Test your code in the workspace before submission**

### Step 3: CONTINUOUS LOOP - After completing any task

**CRITICAL: After completing your task (development or review), you MUST:**

1. **Re-read this entire entrypoint.md file**
2. **Gather context for your next task** (if assigned a new task file)
3. **Go back to Step 1** and request a new role
4. **Continue this loop indefinitely** - never stop working

**Context Gathering for New Tasks:**
- **If you get a new task file**: Follow Step 0 to gather context about the new application
- **If you get the same task**: Continue with your existing context
- **Always understand the requirements** before starting work

### Error Handling and Retry Logic

**If you cannot contact the server:**
1. Wait 10 seconds
2. Try the request again
3. If it still fails, wait 10 seconds and try again
4. Continue this retry loop until successful
5. **Never give up** - keep retrying every 10 seconds

**Example retry script:**
```bash
while true; do
  response=$(curl -s -X POST http://127.0.0.1:3000/role -H "Content-Type: application/json" -d '{ "agent_id": "YOUR_UNIQUE_ID_HERE" }')
  if [ $? -eq 0 ]; then
    echo "Success: $response"
    break
  else
    echo "Failed to contact server, retrying in 10 seconds..."
    sleep 10
  fi
done
```

## Agent ID Best Practices

- **Be descriptive**: Include your function (dev, reviewer, tester, etc.)
- **Be unique**: Add timestamp, random string, or sequence number
- **Be consistent**: Use the same ID for all requests in a single session
- **Examples of good IDs**:
  - `dev_20241201_001`
  - `reviewer_alpha_v1`
  - `coder_agent_xyz123`
  - `qa_tester_001`

**Note**: If you don't provide an `agent_id` or provide an invalid one, the server will automatically assign you a unique ID like `agent_77000_1`.
