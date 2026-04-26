# PRD: The Event Horizon (Infrastructure Monitor) v3.0

## 1. Project Overview & Business Objective
**Project Name:** The Event Horizon
**Purpose:** A real-time, AI-driven observability platform that actively hunts for CI/CD failures across the world's most complex repositories to provide granular Root Cause Analysis (RCA).
**Business Objective:** To automate the "First Responder" role in DevOps. By isolating the exact failing step and runner environment, this system provides actionable intelligence that maps pipeline crashes directly to specific commits and infrastructure limits.

## 2. System Architecture (Deep-Hunter Pattern)
The system operates as a distributed, containerized pipeline.

### A. Ingestion Layer (The Scout - Golang)
* **Strategy:** Active Hunter polling of 18 Tier-1 repos (e.g., Kubernetes, React, Rust, Next.js).
* **Granularity:** Two-stage polling. 1. Identifies failed runs. 2. Sub-queries the `jobs` endpoint to isolate the exact worker node failure.
* **Context Enrichment:** JSON payloads include:
    * `failing_steps`: Array of specific steps that failed.
    * `runner_labels`: Environment tags (e.g., `ubuntu-latest`, `self-hosted`).
    * `vcs_hooks`: HeadBranch and HeadSHA for commit-level mapping.
* **Optimization:** 30s ticker with `ETag` validation.

### B. Orchestration Layer (The Brain - Python)
* **Mechanism:** 1. Fetches logs only for the `failing_steps`. 2. Analyzes OS/Environment issues via `runner_labels`. 3. Correlates with RAG-based DevOps docs.
* **Output:** Professional Markdown Post-Mortem and Actionable JSON Event (e.g., `RETRY_JOB`).

### C. Infrastructure
* **Docker Compose:** Full host isolation.
* **Redis:** High-speed event-driven backbone.
* **ChromaDB:** Indexed with K8s, Terraform, and Cloud documentation.

## 3. Tooling & Tech Stack
* **Golang:** High-concurrency polling and Job-level extraction.
* **Python:** LangGraph orchestration and RCA logic.
* **Redis:** Event buffer.
* **Ollama:** Local parsing of specific failed log fragments.

## 4. Future Extensibility
* **Auto-Recovery Bot:** Consumes JSON events to trigger GitHub `reruns` for transient failures.
* **Global Outage Tracker:** Correlates failures across different repos to identify upstream outages (e.g., NPM or AWS downtime).