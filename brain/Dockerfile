FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./

RUN pip install .

COPY src/ ./src/
COPY scripts/ ./scripts/

ENV PYTHONPATH=/app/src
ENV PYTHONUNBUFFERED=1

ENV GITHUB_TOKEN="" \
    REDIS_URL="redis://redis:6379" \
    REDIS_QUEUE="scout:failures" \
    CHROMA_URL="http://chromadb:8000" \
    CHROMA_COLLECTION="devops-docs" \
    OLLAMA_URL="http://ollama:11434" \
    OLLAMA_MODEL="qwen3:8b" \
    REPORTS_DIR="/app/reports"

CMD ["python", "-m", "src.main"]