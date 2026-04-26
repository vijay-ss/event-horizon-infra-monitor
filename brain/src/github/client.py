import httpx
from typing import Optional


class GitHubClient:
    def __init__(self, token: str):
        self.token = token
        self.base_url = "https://api.github.com"
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }

    def _request(self, method: str, endpoint: str, **kwargs) -> dict:
        url = f"{self.base_url}{endpoint}"
        with httpx.Client() as client:
            response = client.request(method, url, headers=self.headers, **kwargs)
            response.raise_for_status()
            return response.json()

    def get_job_logs(self, owner: str, repo: str, job_id: int) -> str:
        """Fetch logs for a specific job."""
        endpoint = f"/repos/{owner}/{repo}/actions/jobs/{job_id}/logs"
        url = f"{self.base_url}{endpoint}"

        with httpx.Client() as client:
            response = client.get(url, headers=self.headers, follow_redirects=True)
            response.raise_for_status()
            return response.text

    def get_job_details(self, owner: str, repo: str, job_id: int) -> dict:
        """Get details of a specific job including steps."""
        endpoint = f"/repos/{owner}/{repo}/actions/jobs/{job_id}"
        return self._request("GET", endpoint)

    def parse_repo(self, full_name: str) -> tuple[str, str]:
        """Parse 'owner/repo' into (owner, repo)."""
        parts = full_name.split("/")
        if len(parts) != 2:
            raise ValueError(f"Invalid repo format: {full_name}")
        return parts[0], parts[1]