import logging
import sys

from .config import load, validate_config
from .github.client import GitHubClient
from .listener import create_listener
from .analyzer.rca import RCAnalyzer
from .analyzer.rag import RagLookup
from .output.postmortem import PostMortemGenerator


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    logger.info("Starting The Brain...")

    config = load()
    validate_config(config)

    logger.info("Connecting to Redis...")
    redis_listener = create_listener(config.redis_url, config.redis_queue)

    logger.info(f"Connecting to ChromaDB at {config.chroma_url}...")
    rag = RagLookup(config.chroma_url, config.chroma_collection)

    logger.info(f"Connecting to Ollama at {config.ollama_url}...")
    analyzer = RCAnalyzer(config.ollama_url, config.ollama_model, rag)

    github_client = GitHubClient(config.github_token)
    postmortem_gen = PostMortemGenerator(config.reports_dir)

    logger.info("Listening for failure events...")
    while True:
        try:
            payload = redis_listener.listen()
            if payload is None:
                continue

            logger.info(f"Received failure for {payload.repo} run #{payload.run_id}")

            owner, repo_name = github_client.parse_repo(payload.repo)

            logs = ""
            for step in payload.failing_steps:
                try:
                    logs += github_client.get_job_logs(owner, repo_name, step.get("id", 0))
                except Exception as e:
                    logger.warning(f"Could not fetch logs: {e}")

            analysis, rag_context, postmortem_text, action = analyzer.analyze(
                payload.model_dump(),
                logs,
            )

            postmortem_gen.generate(
                payload.model_dump(),
                analysis,
                rag_context,
                postmortem_text,
                action,
            )

            logger.info(f"Completed analysis for {payload.repo}")

        except KeyboardInterrupt:
            logger.info("Shutting down...")
            break
        except Exception as e:
            logger.error(f"Error processing: {e}")
            continue

    redis_listener.close()


if __name__ == "__main__":
    main()