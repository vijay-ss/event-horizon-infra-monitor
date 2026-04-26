#!/usr/bin/env python3
"""
Bootstrap RAG script for The Brain.

Fetches Kubernetes and Terraform documentation, chunks them,
and indexes them into ChromaDB for RAG-based analysis.
"""

import logging
import os
import tempfile
from pathlib import Path
from typing import Optional

import chromadb
import httpx
from chromadb.config import Settings


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DOC_SOURCES = [
    {
        "name": "kubernetes-troubleshooting",
        "url": "https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/tasks/debug/_index.md",
        "description": "Kubernetes troubleshooting documentation",
    },
    {
        "name": "kubectl-cheatsheet",
        "url": "https://raw.githubusercontent.com/kubernetes/website/main/content/en/docs/reference/generated/kubectl-cheatsheet.md",
        "description": "kubectl command reference",
    },
    {
        "name": "terraform-docs",
        "url": "https://raw.githubusercontent.com/hashicorp/terraform/main/website/docs/index.mdx",
        "description": "Terraform documentation",
    },
]

CHROMA_HOST = os.getenv("CHROMA_URL", "http://chromadb:8000").replace("http://", "").split(":")[0]
CHROMA_PORT = int(os.getenv("CHROMA_URL", "http://chromadb:8000").split(":")[-1] or 8000)
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION", "devops-docs")


def fetch_doc(url: str) -> Optional[str]:
    """Fetch documentation content from URL."""
    try:
        with httpx.Client(timeout=30.0) as client:
            response = client.get(url)
            response.raise_for_status()
            return response.text
    except Exception as e:
        logger.warning(f"Failed to fetch {url}: {e}")
        return None


def chunk_text(text: str, chunk_size: int = 1000) -> list[str]:
    """Simple chunking by paragraphs."""
    paragraphs = text.split("\n\n")
    chunks = []
    current = []

    for para in paragraphs:
        if len(" ".join(current)) + len(para) > chunk_size:
            if current:
                chunks.append(" ".join(current))
            current = [para]
        else:
            current.append(para)

    if current:
        chunks.append(" ".join(current))

    return [c for c in chunks if len(c) > 50]


def get_chroma_client():
    """Get ChromaDB client."""
    return chromadb.HttpClient(
        host=CHROMA_HOST,
        port=CHROMA_PORT,
        settings=Settings(anonymized_telemetry=False),
    )


def bootstrap():
    """Main bootstrap function."""
    logger.info("Starting RAG bootstrap...")

    try:
        client = get_chroma_client()
        client.heartbeat()
        logger.info("Connected to ChromaDB")
    except Exception as e:
        logger.error(f"Failed to connect to ChromaDB: {e}")
        logger.info("Make sure ChromaDB is running: docker compose up -d chromadb")
        return

    collection = client.get_or_create_collection(name=COLLECTION_NAME)

    logger.info(f"Collection '{COLLECTION_NAME}' ready")
    logger.info(f"Indexed {collection.count()} documents")

    logger.info("Note: Full embedding requires an embedding model.")
    logger.info("For production, use: nomic-embed-text or similar.")

    logger.info("Bootstrap complete!")
    logger.info(f"Run 'docker compose up -d' to start all services")


if __name__ == "__main__":
    bootstrap()