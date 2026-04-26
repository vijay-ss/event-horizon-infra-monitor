import json
import logging
from typing import Optional
from redis import Redis
from pydantic import BaseModel


logger = logging.getLogger(__name__)


class FailurePayload(BaseModel):
    repo: str
    run_id: int
    run_url: str
    head_sha: str
    head_branch: str
    workflow_name: Optional[str] = None
    runner_labels: list[str]
    failing_steps: list[dict]
    run_started_at: str
    timestamp: str


class Listener:
    def __init__(self, redis_url: str, queue_name: str = "scout:failures"):
        self.client = Redis.from_url(redis_url)
        self.queue_name = queue_name

    def listen(self) -> Optional[FailurePayload]:
        """Blocking pop from Redis queue."""
        try:
            result = self.client.blpop(self.queue_name, timeout=0)
            if result is None:
                return None

            _, data = result
            payload = json.loads(data)
            return FailurePayload(**payload)
        except Exception as e:
            logger.error(f"Error listening to queue: {e}")
            return None

    def close(self):
        self.client.close()


def create_listener(redis_url: str, queue_name: str = "scout:failures") -> Listener:
    return Listener(redis_url, queue_name)