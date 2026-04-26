import logging
import httpx
from typing import Optional


logger = logging.getLogger(__name__)


class OllamaClient:
    def __init__(self, base_url: str, model: str = "qwen3:8b"):
        self.base_url = base_url
        self.model = model

    def generate(self, prompt: str, temperature: float = 0.3) -> str:
        """Generate completion using Ollama."""
        url = f"{self.base_url}/api/generate"

        payload = {
            "model": self.model,
            "prompt": prompt,
            "temperature": temperature,
            "stream": False,
        }

        try:
            with httpx.Client(timeout=120.0) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
                return result.get("response", "")
        except Exception as e:
            logger.error(f"Ollama generation failed: {e}")
            raise

    def chat(self, messages: list[dict], temperature: float = 0.3) -> str:
        """Chat completion using Ollama."""
        url = f"{self.base_url}/api/chat"

        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }

        try:
            with httpx.Client(timeout=120.0) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                result = response.json()
                return result.get("message", {}).get("content", "")
        except Exception as e:
            logger.error(f"Ollama chat failed: {e}")
            raise

    def health_check(self) -> bool:
        """Check if Ollama is running and model is available."""
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.get(f"{self.base_url}/api/tags")
                if response.status_code != 200:
                    return False
                models = response.json().get("models", [])
                return any(m.get("name", "").startswith(self.model.split(":")[0]) for m in models)
        except Exception as e:
            logger.error(f"Ollama health check failed: {e}")
            return False