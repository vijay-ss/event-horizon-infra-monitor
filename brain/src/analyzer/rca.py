import logging
import subprocess
import json
from typing import TypedDict
from langgraph.graph import StateGraph, END
from .rag import RagLookup
from ..github.client import GitHubClient


logger = logging.getLogger(__name__)


class RCAState(TypedDict):
    payload: dict
    logs: str
    analysis: str
    rag_context: str
    postmortem: str
    action: str


SYSTEM_PROMPT = """You are a DevOps Root Cause Analysis expert. Analyze CI/CD failure logs to identify:
1. The root cause of the failure
2. Environment-specific issues (OS, runner type, dependencies)
3. Whether this is a transient or permanent failure
4. Recommended actions

Provide a concise but thorough analysis."""


POSTMORTEM_PROMPT = """Generate a professional Markdown post-mortem report for this CI/CD failure.

## Summary
Repo: {repo}
Branch: {branch}
SHA: {sha}
Workflow: {workflow}

## Failure Analysis
{analysis}

## Relevant Documentation
{rag_context}

## Recommended Action
{action}

Be concise and actionable."""


class RCAnalyzer:
    def __init__(self, ollama_url: str, model: str, rag: RagLookup):
        self.ollama_url = ollama_url
        self.model = model
        self.rag = rag

    def _call_llm(self, prompt: str, system: str = "") -> str:
        """Direct Ollama API call via subprocess."""
        logger.info("Building LLM payload...")
        messages = [{"role": "user", "content": prompt[:500]}]
        if system:
            messages.insert(0, {"role": "system", "content": system[:200]})

        payload = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "num_ctx": 2048,
                "num_predict": 256,
            },
        }
        payload_str = json.dumps(payload)

        logger.info(f"Running curl to {self.ollama_url}...")
        cmd = [
            "curl", "-s", "-X", "POST",
            f"{self.ollama_url}/api/chat",
            "-H", "Content-Type: application/json",
            "-d", payload_str,
        ]
        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=60,
            )
            logger.info(f"curl returned: {result.returncode}")
            if result.returncode != 0:
                logger.error(f"curl failed: {result.stderr}")
                return f"Error: {result.stderr}"

            stdout = result.stdout.strip()
            logger.info(f"curl stdout raw: {stdout[:200]}")

            if not stdout:
                return "Empty response from LLM"

            if stdout.startswith("Error:") or not stdout.startswith("{"):
                return stdout

            try:
                data = json.loads(stdout)
            except json.JSONDecodeError as e:
                logger.error(f"Invalid JSON: {e}, stdout: {stdout[:100]}")
                return f"Invalid JSON response: {stdout[:100]}"

            if isinstance(data, str):
                return data

            if not isinstance(data, dict):
                return f"Unexpected response type: {type(data)}"

            if "error" in data:
                logger.error(f"Ollama error: {data['error']}")
                return f"Ollama error: {data['error']}"

            message = data.get("message", {})
            if isinstance(message, dict):
                content = message.get("content", "")
            elif message:
                content = str(message)
            else:
                content = ""

            if isinstance(content, str):
                return content
            elif isinstance(content, dict):
                return content.get("content", str(content))
            else:
                return str(content)
        except subprocess.TimeoutExpired:
            logger.error("LLM request timed out")
            return "LLM request timed out"
        except Exception as e:
            logger.error(f"LLM call failed: {e}")
            return f"Error: {str(e)}"

    def analyze(self, payload: dict, logs: str) -> tuple[str, str, str]:
        """Run full RCA analysis."""
        logger.info(f"Starting RCA with logs length: {len(logs)}")
        state = RCAState(
            payload=payload,
            logs=logs,
            analysis="",
            rag_context="",
            postmortem="",
            action="INVESTIGATE",
        )

        graph = self._build_graph()
        logger.info("Invoking RCA graph...")
        result = graph.invoke(state)
        logger.info("RCA graph completed")

        return result["analysis"], result["rag_context"], result["postmortem"], result["action"]

    def _build_graph(self) -> StateGraph:
        graph = StateGraph(RCAState)

        graph.add_node("fetch_logs", self._fetch_logs_node)
        graph.add_node("analyze", self._analyze_node)
        graph.add_node("rag_lookup", self._rag_lookup_node)
        graph.add_node("generate_report", self._generate_report_node)

        graph.set_entry_point("fetch_logs")
        graph.add_edge("fetch_logs", "analyze")
        graph.add_edge("analyze", "rag_lookup")
        graph.add_edge("rag_lookup", "generate_report")
        graph.add_edge("generate_report", END)

        return graph.compile()

    def _fetch_logs_node(self, state: RCAState) -> RCAState:
        return state

    def _analyze_node(self, state: RCAState) -> RCAState:
        payload = state["payload"]
        logs = state["logs"]

        prompt = f"""Analyze this CI/CD failure:

Failing Steps: {payload.get('failing_steps', [])}
Runner Labels: {payload.get('runner_labels', [])}

Log Excerpt:
{logs[:1000]}

Provide root cause, environment factors, failure type (transient/permanent)."""
        logger.info(f"Sending analysis request to LLM (prompt length: {len(prompt)})")
        try:
            response_text = self._call_llm(prompt, SYSTEM_PROMPT)
            logger.info(f"Analysis response received: {len(response_text)} chars")
            state["analysis"] = str(response_text)
        except Exception as e:
            logger.error(f"Analysis failed: {e}")
            state["analysis"] = "Analysis unavailable"

        return state

    def _rag_lookup_node(self, state: RCAState) -> RCAState:
        analysis = state["analysis"]
        payload = state["payload"]

        query = f"{analysis} {payload.get('runner_labels', [])}"
        logger.info(f"Performing RAG lookup for: {query[:100]}...")
        try:
            context = self.rag.lookup(query)
            logger.info(f"RAG lookup completed: {len(context)} chars")
            state["rag_context"] = str(context)
        except Exception as e:
            logger.error(f"RAG lookup failed: {e}")
            state["rag_context"] = "No relevant documentation found"

        return state

    def _generate_report_node(self, state: RCAState) -> RCAState:
        payload = state["payload"]

        logger.info("Generating post-mortem report...")
        try:
            try:
                analysis_str = str(state.get("analysis", ""))
                rag_str = str(state.get("rag_context", ""))
                action_str = str(state.get("action", "INVESTIGATE"))
                sha_val = str(payload.get("head_sha", ""))[:7] if payload.get("head_sha") else ""

                prompt = f"""Generate a professional Markdown post-mortem report for this CI/CD failure.

## Summary
Repo: {payload.get('repo', '')}
Branch: {payload.get('head_branch', '')}
SHA: {sha_val}
Workflow: {payload.get('workflow_name', 'Unknown')}

## Failure Analysis
{analysis_str}

## Relevant Documentation
{rag_str}

## Recommended Action
{action_str}

Be concise and actionable."""
            except Exception as fmt_err:
                logger.error(f"Prompt formatting failed: {fmt_err}")
                state["postmortem"] = f"# Post-Mortem Generation Failed\n\nPrompt error: {fmt_err}"
                return state

            logger.info(f"Postmortem prompt length: {len(prompt)}")
            response_text = self._call_llm(prompt)
            logger.info(f"Post-mortem response length: {len(response_text)}")
            state["postmortem"] = response_text
        except Exception as e:
            logger.error(f"Report generation failed: {e}", exc_info=True)
            state["postmortem"] = f"# Post-Mortem Generation Failed\n\n{str(e)}"

        return state