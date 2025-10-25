import time, requests

class OllamaClient:
    def __init__(self, url: str, model: str, logger):
        self.url = url; self.model = model; self.logger = logger

    def generate(self, prompt: str, retries: int = 3):
        payload = {"model": self.model, "prompt": prompt, "stream": False}
        backoff = 1.0; last_err = None
        
        # Check if Ollama is running first
        try:
            test_response = requests.get("http://localhost:11434/api/tags", timeout=5)
            if test_response.status_code != 200:
                raise RuntimeError("Ollama server is not responding properly")
        except Exception as e:
            raise RuntimeError(f"Ollama server is not running or accessible: {e}")
        
        for attempt in range(1, retries + 1):
            try:
                r = requests.post(self.url, json=payload, timeout=60)
                r.raise_for_status()
                data = r.json()
                return data.get("response") or data.get("message") or str(data)
            except requests.exceptions.ConnectionError as e:
                last_err = e
                self.logger.log(f"Ollama connection error attempt {attempt}: {e}")
                if attempt < retries:
                    self.logger.log("Please ensure Ollama is running: 'ollama serve'")
            except requests.exceptions.HTTPError as e:
                last_err = e
                self.logger.log(f"Ollama HTTP error attempt {attempt}: {e}")
                if "500" in str(e):
                    self.logger.log("Ollama server error - check if model exists: 'ollama list'")
            except Exception as e:
                last_err = e
                self.logger.log(f"Ollama error attempt {attempt}: {e}")
            
            if attempt < retries:
                import time as _t
                _t.sleep(backoff)
                backoff *= 2
        
        raise RuntimeError(f"Ollama failed after {retries} attempts: {last_err}")
