# AGENTS.md - Event Horizon Infrastructure Monitor

## Architecture

| Layer | Service | Language | Purpose |
|-------|---------|----------|---------|
| Ingestion | The Scout | Go | Polls 18 Tier-1 repos, extracts failed jobs |
| Orchestration | The Brain | Python (LangGraph) | Logs analysis, RCA, DevOps doc correlation |
| Backend | Redis + ChromaDB + Ollama | - | Event bus, RAG, local LLM |

## Directory Structure

```
scout/                         # Go ingestion service
├── cmd/scout/main.go          # Entry point
├── internal/
│   ├── config/config.go       # Config + 18 monitored repos
│   ├── github/client.go       # GitHub API + rate limiting + ETag
│   ├── polling/hunter.go      # 30s ticker loop
│   ├── enrichment/failures.go # Payload builder
│   └── redis/publisher.go     # Redis queue push
├── go.mod
└── Dockerfile

brain/                         # Python orchestration
├── src/
│   ├── main.py               # Entry point
│   ├── config.py             # Config loading
│   ├── github/client.py      # GitHub API client
│   ├── redis/listener.py    # BLPOP from queue
│   ├── analyzer/
│   │   ├── rca.py           # LangGraph workflow
│   │   └── rag.py           # ChromaDB queries
│   ├── llm/ollama_client.py # Qwen3 integration
│   └── output/postmortem.py # Markdown + JSON generation
├── scripts/bootstrap_rag.py  # Docs fetcher + embedder
├── pyproject.toml
└── Dockerfile

docker-compose.yml            # Full stack
.env.example                  # Template (non-sensitive defaults)
.env                          # Local override (GITHUB_TOKEN only)
reports/                      # Host-mounted volume
```

## Developer Commands

```bash
# 1. Configure environment (add your GitHub token)
cp .env.example .env
# Edit .env and add: GITHUB_TOKEN=ghp_xxxx

# 2. Start Ollama on host (separate terminal)
ollama serve

# 3. Start stack
docker compose up -d

# View logs
docker compose logs -f scout
docker compose logs -f brain

# Run tests
docker compose run --rm scout go test ./...
docker compose run --rm brain pytest
```

## Environment Variables

Set in `docker-compose.yml` with defaults. Override at runtime:

| Variable | Default | How to Override |
|----------|---------|------------------|
| `GITHUB_TOKEN` | (empty) | Edit `.env` or `export GITHUB_TOKEN=...` |
| `REDIS_URL` | redis://redis:6379 | `export REDIS_URL=...` |
| `CHROMA_URL` | http://chromadb:8000 | `export CHROMA_URL=...` |
| `OLLAMA_URL` | http://host.docker.internal:11434 | `export OLLAMA_URL=...` |
| `OLLAMA_MODEL` | qwen2.5-coder:7b | `export OLLAMA_MODEL=...` |
| `POLL_INTERVAL` | 30s | `export POLL_INTERVAL=...` |

## Monitored Repos (18 Tier-1)

1. kubernetes/kubernetes
2. facebook/react
3. rust-lang/rust
4. vercel/next.js
5. microsoft/vscode
6. nodejs/node
7. tensorflow/tensorflow
8. python/cpython
9. golang/go
10. grafana/grafana
11. hashicorp/terraform
12. docker/cli
13. prometheus/prometheus
14. istio/istio
15. elastic/elasticsearch
16. flutter/flutter
17. ansible/ansible
18. grafana/loki

## Rate Limiting

- GitHub API: 5000 requests/hour (token bucket in Go client)
- Scout respects `X-RateLimit-*` headers and ETag caching

## Reports Output

- Location: `./reports/` (host-mounted volume)
- Format: `{repo}_{run_id}_{timestamp}.md` (Post-Mortem)
- Format: `{repo}_{run_id}_{timestamp}.json` (Actionable event)

## Build Order

1. Start Ollama on host: `ollama serve`
2. `docker compose up -d redis chromadb` (start dependencies)
3. `docker compose build` (build scout + brain)
4. `docker compose up -d` (start all services)

## Notes

- **Ollama on host**: Run `ollama serve` in a terminal before starting Docker
- **No MCP**: Uses direct GitHub REST API (not MCP)
- **Model**: qwen2.5-coder:7b (code-specialized, ~4.6GB)
- **ChromaDB**: RAG collection created on startup
- **MacBook 16GB**: Model fits comfortably with system