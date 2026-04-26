import os
from pathlib import Path
from typing import Optional
from pydantic import BaseModel


class Config(BaseModel):
    github_token: str
    redis_url: str
    redis_queue: str = "scout:failures"
    chroma_url: str
    chroma_collection: str = "devops-docs"
    ollama_url: str
    ollama_model: str = "qwen3:8b"
    reports_dir: Path = Path("/app/reports")


def load() -> Config:
    return Config(
        github_token=os.getenv("GITHUB_TOKEN", ""),
        redis_url=os.getenv("REDIS_URL", "redis://redis:6379"),
        redis_queue=os.getenv("REDIS_QUEUE", "scout:failures"),
        chroma_url=os.getenv("CHROMA_URL", "http://chromadb:8000"),
        chroma_collection=os.getenv("CHROMA_COLLECTION", "devops-docs"),
        ollama_url=os.getenv("OLLAMA_URL", "http://ollama:11434"),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen3:8b"),
        reports_dir=Path(os.getenv("REPORTS_DIR", "/app/reports")),
    )


def validate_config(config: Config) -> None:
    if not config.github_token:
        raise ValueError("GITHUB_TOKEN is required")
    config.reports_dir.mkdir(parents=True, exist_ok=True)