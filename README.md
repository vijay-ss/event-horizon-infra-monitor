# Event Horizon Infrastructure Monitor

An AI‑driven, real‑time CI/CD observability platform that continuously monitors the CI pipelines of 18 of the world’s most active open‑source repositories. When a workflow fails, the system extracts the failing step, enriches the payload with runner information and commit context, runs a local LLM‑powered root‑cause analysis (RCA), and generates a professional Markdown post‑mortem along with a structured JSON event.

## Architecture Diagram

```
               +-------------------+
               |   GitHub API      |
               +--------+----------+
                        |
      +-----------------v-----------------+
      |            The Scout (Go)         |
      |  - Polls 18 repos every 30 s      |
      |  - Enriches payload               |
      +-----------------+-----------------+
                        |
                Redis Queue (scout:failures)
                        |
      +-----------------v-----------------+
      |            The Brain (Python)     |
      |  - Listens on Redis (BLPOP)       |
      |  - Fetches job logs               |
      |  - RAG lookup (ChromaDB)          |
      |  - LLM analysis (Ollama qwen3:8b) |
      +-----------------+-----------------+
                        |
            +-----------v-----------+
            |   Output Reports      |
            |   • *.md (Post‑mortem)
            |   • *.json (Action)   |
            +-----------------------+

Supporting Services:
  - Redis      (event bus)
  - ChromaDB   (RAG vector store)
  - Ollama     (local LLM inference)
```

## Table of Contents

1. [Introduction](#introduction)  
2. [Architecture](#architecture)  
3. [Technology Stack](#technology-stack)  
4. [System Components](#system-components)  
5. [Key Features](#key-features)  
6. [Quick Start](#quick-start)  
7. [Configuration](#configuration)  
8. [How It Works](#how-it-works)  
9. [Output Formats](#output-formats)  
10. [Future Enhancements](#future-enhancements)  
11. [License](#license)

---

## Introduction

### Project Overview
Event Horizon Infrastructure Monitor continuously watches the CI/CD pipelines of 18 of the world’s most active open‑source repositories. When a workflow fails, the system extracts the failing step, enriches the payload with runner labels, commit SHA, and branch information, and then runs an AI‑driven Root‑Cause Analysis. The result is a professional Markdown post‑mortem and a structured JSON event that downstream automation can consume (e.g., auto‑rerun bots).

### Why it matters
* Thousands of CI/CD failures occur daily; manual triage consumes valuable engineering time.  
* Immediate, context‑aware diagnostics accelerate incident resolution.  
* All analysis runs locally – no external data leakage, low cost, reproducible on a single laptop.

---

## Architecture

| Layer | Service | Language | Role |
|-------|---------|----------|------|
| **Ingestion** | **The Scout** | Go | Polls GitHub, extracts failing jobs, pushes enriched JSON to Redis |
| **Orchestration** | **The Brain** | Python (LangGraph) | Consumes queue, fetches logs, runs RAG‑enhanced LLM analysis, writes reports |
| **Backend** | Redis / ChromaDB / Ollama | – | Event bus, vector store for documentation, local LLM server |

The data flow is simple: **Scout → Redis → Brain → Reports**.  The Scout performs a two‑stage poll (failed runs → job details), pushes a payload to the `scout:failures` queue, and the Brain processes each payload to generate output.

---

## Technology Stack

| Category | Technology | Version | Purpose |
|----------|------------|---------|---------|
| Language | Go | 1.21 | High‑concurrency ingestion |
|          | Python | 3.11 | LangGraph orchestration |
| Container | Docker | latest | Service isolation |
| Orchestration | Docker‑Compose | v3.8 | Multi‑service launch |
| Queue | Redis | 7‑alpine | Event bus |
| Vector DB | ChromaDB | latest | Retrieval‑Augmented Generation |
| LLM Engine | Ollama | latest | Local inference (qwen3:8B) |
| Libraries | go‑github, go‑redis, langgraph, langchain, chromadb, httpx | – | API clients / workflow |

---

## System Components

- **`scout/`** – Go ingestion service
  - `cmd/scout/main.go` – entry point
  - `internal/config/config.go` – repo list & env handling
  - `internal/github/client.go` – GitHub API wrapper with rate‑limiting & ETag cache
  - `internal/polling/hunter.go` – 30 s ticker loop
  - `internal/enrichment/failures.go` – payload construction
  - `internal/redis/publisher.go` – push to Redis

- **`brain/`** – Python analysis service
  - `src/main.py` – entry point
  - `src/config.py` – loads environment variables
  - `src/github/client.py` – log fetching
  - `src/redis/listener.py` – BLPOP consumer
  - `src/analyzer/rca.py` – LangGraph RCA workflow
  - `src/analyzer/rag.py` – ChromaDB lookup
  - `src/llm/ollama_client.py` – Ollama wrapper (qwen3:8b) 
  - `src/output/postmortem.py` – Markdown & JSON generation
  - `scripts/bootstrap_rag.py` – seed RAG docs (Kubernetes & Terraform) 

- **`docker-compose.yml`** – orchestrates Redis, ChromaDB, Ollama, Scout, Brain.
- **`reports/`** – host‑mounted volume where Markdown and JSON outputs appear.

---

## Key Features

- **Active‑Hunter polling** – 30 s ticker checks 18 Tier‑1 repositories without needing webhooks.
- **Two‑stage discovery** – First fetch failed workflow runs, then query job details to isolate the exact failing step.
- **ETag‑based caching** – Avoids redundant GitHub API calls.
- **Token‑bucket rate limiting** – Guarantees ≤ 5 000 requests / hour (GitHub limit).
- **LangGraph state machine** – Deterministic, testable RCA pipeline.
- **Retrieval‑Augmented Generation** – ChromaDB stores Kubernetes & Terraform documentation; the LLM can query them during analysis.
- **Local LLM (qwen3 8B)** – No external API costs; runs entirely on the host machine.
- **Host‑mounted reports** – Human‑readable Markdown and machine‑readable JSON appear in `./reports/`.
- **Extensible architecture** – Future bots can consume the JSON events for auto‑rerun or alerting.

---

## Quick Start

**Prerequisites**
- Docker & Docker‑Compose installed
- GitHub Personal Access Token with `repo` and `workflow` scopes
- ≥ 16 GB RAM (required for qwen3 8B)

**1️⃣ Configure credentials**
```bash
cp .env.example .env
# Edit .env and set:
#   GITHUB_TOKEN=ghp_XXXXXXXXXXXXXXXXXXXXXXXX
```

**2️⃣ Launch infrastructure services**
```bash
docker compose up -d redis chromadb ollama
```

**3️⃣ Pull the LLM model (run once)**
```bash
docker compose exec ollama ollama pull qwen3:8b
```

**4️⃣ Build & start the application**
```bash
docker compose up -d   # builds Scout & Brain if not already built
```

**5️⃣ View logs**
```bash
docker compose logs -f scout
docker compose logs -f brain
```

**6️⃣ Verify output**
```bash
ls -l ./reports/
```
You should see files named `<repo>_<runID>_<timestamp>.md` and `<repo>_<runID>_<timestamp>.json`.

---

## Configuration

| Variable | Default | How to override |
|----------|---------|-----------------|
| `GITHUB_TOKEN` | (required) | Edit `.env` or `export GITHUB_TOKEN=...` |
| `REDIS_URL` | `redis://redis:6379` | `export REDIS_URL=...` |
| `REDIS_QUEUE` | `scout:failures` | `export REDIS_QUEUE=...` |
| `CHROMA_URL` | `http://chromadb:8000` | `export CHROMA_URL=...` |
| `CHROMA_COLLECTION` | `devops-docs` | `export CHROMA_COLLECTION=...` |
| `OLLAMA_URL` | `http://ollama:11434` | `export OLLAMA_URL=...` |
| `OLLAMA_MODEL` | `qwen3:8b` | `export OLLAMA_MODEL=...` |
| `POLL_INTERVAL` | `30s` | `export POLL_INTERVAL=...` |

These variables are interpolated in `docker-compose.yml` using `${VAR:-default}` syntax, so missing entries fall back to the defaults.

---

## How It Works

1. **Scout polls GitHub** – Calls the GitHub API to list failed workflow runs for each monitored repository.
   ```go
   // GET /repos/{owner}/{repo}/actions/runs?status=failure
   runs, _, err := client.Actions.ListRepositoryWorkflowRuns(ctx, owner, repo, opts)
   ```
2. **Two‑stage enrichment** – For each failed run the Scout fetches the associated jobs to isolate the failing step and collect runner labels.
   ```go
   // GET /repos/{owner}/{repo}/actions/runs/{run_id}/jobs
   jobs, err := client.Actions.ListWorkflowJobs(ctx, owner, repo, runID, nil)
   ```
3. **Push to Redis** – The enriched payload (repo, run ID, failing steps, runner labels, SHA, branch, timestamp) is serialized to JSON and `RPUSH`ed onto the `scout:failures` list.
4. **Brain consumes the queue** – Uses `BLPOP` to block until a payload arrives.
5. **Log fetch** – The Brain fetches raw logs for each failing job via the GitHub `jobs/{job_id}/logs` endpoint.
6. **RAG lookup** – The log‑derived analysis string is sent to ChromaDB to retrieve relevant documentation (Kubernetes troubleshooting, Terraform provider docs, etc.).
7. **LLM analysis** – The combined context is passed to Ollama (qwen3:8B) which produces a concise root‑cause analysis and a recommended action.
8. **Report generation** – `postmortem.py` writes two files to `./reports/`:
   - **Markdown** – human‑readable post‑mortem.
   - **JSON** – structured event (`action`, `reasoning`, `confidence`).
9. **Result** – Engineers can read the Markdown immediately, and automation can act on the JSON.

---

## Output Formats

### Markdown Post‑Mortem (example)
```markdown
# Post‑Mortem: kubernetes/kubernetes

**Run ID:** 23556600061
**Branch:** main
**SHA:** a1b2c3d4
**Timestamp:** 2024‑01‑15T10:30:00Z

---

## Failure Summary
- **Failing Steps:** Test (unit)
- **Runner Labels:** ubuntu‑latest, x64

---

## Root Cause Analysis
The test timed out due to a transient network error in the CI runner. Retrying the job is expected to succeed.

---

## Relevant Documentation
- *Kubernetes troubleshooting guide* – <https://kubernetes.io/docs/tasks/debug/>
- *GitHub Actions runner FAQ* – <https://docs.github.com/actions/using-github-hosted-runners/about-github-hosted-runners>

---

## Recommended Action
**RETRY_JOB** – The failure appears flaky; a rerun should succeed.

---

*Generated by Event Horizon – 2024‑01‑15 10:30 UTC*
```

### JSON Event (example)
```json
{
  "repo": "kubernetes/kubernetes",
  "run_id": 23556600061,
  "action": "RETRY_JOB",
  "reasoning": "Test timed out; probable transient network issue",
  "confidence": 0.85,
  "timestamp": "2024-01-15T10:30:00Z"
}
```

---

## Future Enhancements

- **Auto‑Recovery Bot** – Consume JSON events and automatically trigger `gh run rerun` for transient failures.
- **Global Outage Tracker** – Correlate failures across the 18 repos to surface upstream service incidents (e.g., NPM registry outage).
- **Slack / Teams integration** – Post concise summaries to a channel for faster visibility.
- **Model selector** – Allow swapping between qwen3‑8B, llama‑3‑8B, or a custom fine‑tuned model via `OLLAMA_MODEL`.
- **Comprehensive test suite** – Increase unit‑test coverage for both Go and Python components.
- **CI status badge** – Add a GitHub Actions badge indicating overall pipeline health.

