import requests
import time
import random

class AgentManagerClient:
    def __init__(self, base_url: str, logger):
        self.base_url = base_url.rstrip("/")
        self.logger = logger
        self.agent_id = f"ollama_worker_{int(time.time())}_{random.randint(1000, 9999)}"

    def get_role(self):
        url = f"{self.base_url}/role"
        payload = {"agent_id": self.agent_id}
        try:
            r = requests.post(url, json=payload, timeout=5)
            r.raise_for_status()
            response = r.json()
            self.logger.log(f"Got role: {response.get('role', 'unknown')} (ID: {response.get('agent_id', self.agent_id)})")
            return response
        except Exception as e:
            self.logger.log(f"Failed to get role: {e}")
            return None

    def get_task(self, role: str):
        endpoint = "edit_task" if str(role).lower() == "developer" else "review_task"
        url = f"{self.base_url}/{endpoint}"
        payload = {"agent_id": self.agent_id}
        try:
            r = requests.post(url, json=payload, timeout=5)
            r.raise_for_status()
            response = r.json()
            if response.get("status") == "wait":
                self.logger.log(f"Agent {self.agent_id}: No {endpoint} tasks available, waiting {response.get('retry_seconds', 10)} seconds")
                return None
            self.logger.log(f"Agent {self.agent_id}: Got {endpoint} task: {response.get('task_file', 'unknown')}")
            return response
        except Exception as e:
            self.logger.log(f"Agent {self.agent_id}: /{endpoint} error: {e}")
            return None

    def submit_review(self, task_file: str, rating: int, comments: str):
        url = f"{self.base_url}/submit_review"
        payload = {
            "agent_id": self.agent_id,
            "task_file": task_file,
            "rating": rating,
            "comments": comments
        }
        try:
            r = requests.post(url, json=payload, timeout=5)
            r.raise_for_status()
            response = r.json()
            self.logger.log(f"Review submitted: rating={rating}, moved to {response.get('moved_to', 'unknown')}")
            return response
        except Exception as e:
            self.logger.log(f"Failed to submit review: {e}")
            return None
