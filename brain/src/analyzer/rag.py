import logging
from typing import Optional
import chromadb
from chromadb.config import Settings


logger = logging.getLogger(__name__)


class RagLookup:
    def __init__(self, chroma_url: str, collection_name: str = "devops-docs"):
        self.client = chromadb.HttpClient(
            host=chroma_url.replace("http://", "").replace("https://", "").split(":")[0],
            port=int(chroma_url.split(":")[-1]) if ":" in chroma_url else 8000,
            settings=Settings(anonymized_telemetry=False)
        )
        self.collection_name = collection_name

    def get_or_create_collection(self):
        try:
            return self.client.get_or_create_collection(name=self.collection_name)
        except Exception as e:
            logger.warning(f"Could not access collection: {e}")
            return None

    def lookup(self, query: str, n_results: int = 5) -> str:
        """Query the RAG knowledge base."""
        collection = self.get_or_create_collection()
        if collection is None:
            return "No documentation indexed yet. Run bootstrap script."

        try:
            results = collection.query(
                query_texts=[query],
                n_results=n_results
            )

            if not results or not results.get("documents"):
                return "No relevant documentation found."

            docs = results["documents"][0]
            return "\n\n".join(docs[:3])
        except Exception as e:
            logger.error(f"RAG lookup failed: {e}")
            return f"RAG lookup error: {str(e)}"

    def health_check(self) -> bool:
        """Check if ChromaDB is accessible."""
        try:
            self.client.heartbeat()
            return True
        except Exception as e:
            logger.error(f"ChromaDB health check failed: {e}")
            return False