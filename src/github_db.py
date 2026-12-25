"""
GitHub Repository JSON Database Engine (`src/github_db.py`)
============================================================

Paragraph Overview:
This module implements the persistence layer of the Student Management System
using a GitHub Repository as a cloud-hosted JSON database—requiring zero
external SQL/NoSQL servers. It communicates with GitHub's official REST v3
Contents API (`https://api.github.com/repos/{owner}/{repo}/contents/{path}`),
reading base64-encoded JSON files and writing updates back as real Git commits.

To ensure the application works reliably both in the cloud (Streamlit Community
Cloud with a GitHub Personal Access Token) and during offline/local college
viva demonstrations (where no token may be configured), the engine operates in
a Dual-Mode architecture:
1. **GitHub Cloud DB Mode**: Active when both `github_repo` ("owner/repo") and
   `github_token` (PAT with `repo` or `contents:write` scope) are supplied.
   Reads and writes go straight to GitHub via HTTPS REST calls, using the file's
   Git blob `sha` for optimistic concurrency control (preventing accidental
   overwrites). Every write also mirrors a backup copy locally.
2. **Local JSON DB Mode**: Active when no token is provided. Reads and writes
   JSON files inside the local `data/` directory of the repository, keeping
   the exact same JSON schema so changes can be committed and pushed via `git`.
"""

from __future__ import annotations

# Standard library imports for Base64 encoding, JSON serialization, and file paths.
import base64
import json
import os
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

# Third-party HTTP client used to call the GitHub REST API.
import requests

# When running inside a browser via Stlite/Pyodide (GitHub Pages hosting),
# patch `requests` to route HTTPS calls through the browser's XHR/Fetch API.
try:
    import pyodide_http  # type: ignore

    pyodide_http.patch_all()
except ImportError:
    # Standard desktop/server CPython execution does not need patching.
    pass


class GitHubDatabaseError(RuntimeError):
    """
    Custom exception raised when a GitHub API or JSON storage operation fails.

    Using a dedicated exception class makes error handling clean in both the
    service layer and the Streamlit UI.
    """


class GitHubJSONDatabase:
    """
    Dual-mode JSON database client backed by GitHub Contents API and local files.

    Paragraph Explanation:
    Each "table" in our database (e.g., `data/students.json`, `data/courses.json`,
    `data/audit_log.json`) is stored as a formatted JSON document inside the
    target GitHub repository. Reading a table fetches and decodes the JSON file;
    writing a table fetches the latest `sha` (if the file already exists) and
    submits an HTTP `PUT` request containing the base64-encoded JSON payload and
    a descriptive Git commit message.
    """

    # Base URL for GitHub's official REST API v3.
    GITHUB_API_BASE = "https://api.github.com"

    def __init__(
        self,
        local_data_dir: str | Path = "data",
        github_repo: Optional[str] = None,
        github_token: Optional[str] = None,
        branch: str = "main",
        timeout_seconds: int = 12,
    ) -> None:
        """
        Initialize the database client with optional GitHub credentials.

        Parameters:
            local_data_dir: Path to the local `data/` directory for fallback/mirroring.
            github_repo: Repository slug in "owner/repo" format (e.g. "user/sms").
            github_token: GitHub Personal Access Token (PAT) for authenticated writes.
            branch: Target Git branch where JSON database files live (default: "main").
            timeout_seconds: HTTP request timeout in seconds to avoid UI hangs.
        """
        # Resolve the local directory path and ensure it exists on disk.
        self.local_data_dir = Path(local_data_dir)
        self.local_data_dir.mkdir(parents=True, exist_ok=True)

        # Read from arguments first, falling back to environment variables if omitted.
        self.github_repo = (github_repo or os.getenv("GITHUB_REPO", "")).strip()
        self.github_token = (github_token or os.getenv("GITHUB_TOKEN", "")).strip()
        self.branch = (branch or os.getenv("GITHUB_BRANCH", "main")).strip() or "main"
        self.timeout_seconds = timeout_seconds

        # Reusable HTTP session improves performance by pooling TLS connections.
        self.session = requests.Session()

    @property
    def is_github_configured(self) -> bool:
        """
        Return True when both a GitHub repository slug and token are present.
        """
        return bool(self.github_repo and "/" in self.github_repo and self.github_token)

    @property
    def active_mode(self) -> str:
        """
        Human-readable label describing the active persistence backend.
        """
        if self.is_github_configured:
            return "GitHub Cloud DB (REST API)"
        return "Local JSON DB (Git-Synced)"

    def _headers(self) -> Dict[str, str]:
        """
        Construct standard HTTP headers required by the GitHub REST API v3.
        """
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        # Attach the Bearer token only when configured.
        if self.github_token:
            headers["Authorization"] = f"Bearer {self.github_token}"
        return headers

    def _local_path(self, filename: str) -> Path:
        """
        Resolve a table filename (e.g., 'students.json') to its local disk path.
        """
        # Strip any leading 'data/' prefix so callers can pass either form safely.
        clean_name = Path(filename).name
        return self.local_data_dir / clean_name

    def _remote_rel_path(self, filename: str) -> str:
        """
        Build the repository-relative path (e.g., 'data/students.json') for GitHub API.
        """
        clean_name = Path(filename).name
        return f"data/{clean_name}"

    def test_github_connection(self) -> Tuple[bool, str]:
        """
        Verify connectivity and permissions against the configured GitHub repository.

        Returns:
            Tuple[bool, str]: (success_flag, diagnostic_status_message)
        """
        if not self.github_repo or "/" not in self.github_repo:
            return False, "GitHub repository must be specified as 'owner/repo'."

        url = f"{self.GITHUB_API_BASE}/repos/{self.github_repo}"
        try:
            response = self.session.get(
                url,
                headers=self._headers(),
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            return False, f"Network error reaching GitHub API: {exc}"

        if response.status_code == 200:
            repo_meta = response.json()
            permissions = repo_meta.get("permissions", {})
            can_push = permissions.get("push", False)
            visibility = "Private" if repo_meta.get("private") else "Public"
            if self.github_token and not can_push:
                return False, (
                    f"Connected to {self.github_repo} ({visibility}), "
                    "but token lacks write/push permission."
                )
            return True, (
                f"Connected to {self.github_repo} ({visibility}) on branch '{self.branch}'."
            )

        if response.status_code == 401:
            return False, "GitHub rejected the token (HTTP 401 Unauthorized)."
        if response.status_code == 404:
            return False, f"Repository '{self.github_repo}' was not found or token lacks access (404)."

        return False, f"GitHub API returned HTTP {response.status_code}: {response.text[:160]}"

    def _github_get_file(self, filename: str) -> Tuple[Any, Optional[str]]:
        """
        Fetch and decode a JSON file plus its Git blob SHA from GitHub Contents API.

        Returns:
            Tuple[Any, Optional[str]]: (parsed_json_data, git_blob_sha_or_None)
        """
        rel_path = self._remote_rel_path(filename)
        url = f"{self.GITHUB_API_BASE}/repos/{self.github_repo}/contents/{rel_path}"

        try:
            response = self.session.get(
                url,
                headers=self._headers(),
                params={"ref": self.branch},
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise GitHubDatabaseError(f"Failed to read '{rel_path}' from GitHub: {exc}") from exc

        # If the file does not exist yet in the repository, return empty list & None SHA.
        if response.status_code == 404:
            return [], None

        if response.status_code != 200:
            raise GitHubDatabaseError(
                f"GitHub read error ({response.status_code}) for '{rel_path}': {response.text[:160]}"
            )

        payload = response.json()
        # GitHub returns file bytes base64-encoded with embedded newlines.
        encoded_content = payload.get("content", "")
        raw_bytes = base64.b64decode(encoded_content)
        decoded_text = raw_bytes.decode("utf-8")

        try:
            parsed = json.loads(decoded_text)
        except json.JSONDecodeError as exc:
            raise GitHubDatabaseError(f"Corrupt JSON inside GitHub file '{rel_path}': {exc}") from exc

        return parsed, payload.get("sha")

    def _github_put_file(
        self,
        filename: str,
        data: Any,
        commit_message: str,
        sha: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Encode Python data as pretty JSON and commit it to GitHub via Contents API.

        Paragraph Explanation:
        When updating an existing file on GitHub, the Contents API requires the
        file's current blob `sha` to guarantee nobody else modified the file in
        the meantime (optimistic concurrency). If `sha` is None, we first query
        GitHub for the latest SHA before sending the `PUT` commit request.
        """
        rel_path = self._remote_rel_path(filename)
        url = f"{self.GITHUB_API_BASE}/repos/{self.github_repo}/contents/{rel_path}"

        # Retrieve current SHA if caller did not supply one.
        if sha is None:
            _, sha = self._github_get_file(filename)

        # Serialize data cleanly with indentation so GitHub diffs remain readable.
        json_text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
        encoded_b64 = base64.b64encode(json_text.encode("utf-8")).decode("ascii")

        body: Dict[str, Any] = {
            "message": commit_message,
            "content": encoded_b64,
            "branch": self.branch,
        }
        # Include SHA only when updating an existing file (omit when creating a new file).
        if sha:
            body["sha"] = sha

        try:
            response = self.session.put(
                url,
                headers=self._headers(),
                json=body,
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise GitHubDatabaseError(f"Failed to commit '{rel_path}' to GitHub: {exc}") from exc

        if response.status_code not in (200, 201):
            raise GitHubDatabaseError(
                f"GitHub commit error ({response.status_code}) for '{rel_path}': {response.text[:200]}"
            )

        return response.json()

    def read_table(self, filename: str, default: Any = None) -> Any:
        """
        Read a JSON database table from GitHub (if configured) or local disk.

        Parameters:
            filename: Table filename, e.g., 'students.json'.
            default: Value returned if the file does not exist yet (defaults to []).
        """
        fallback = [] if default is None else default

        # Cloud path: fetch live data from GitHub repository when configured.
        if self.is_github_configured:
            data, _ = self._github_get_file(filename)
            # Keep local mirror synchronized with cloud state.
            self._write_local_file(filename, data if data is not None else fallback)
            return data if data is not None else fallback

        # Local path: read JSON file from the local data/ folder.
        local_file = self._local_path(filename)
        if not local_file.exists():
            return fallback

        try:
            with local_file.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        except json.JSONDecodeError as exc:
            raise GitHubDatabaseError(f"Invalid JSON in local file '{local_file}': {exc}") from exc

    def write_table(
        self,
        filename: str,
        data: Any,
        commit_message: str = "Update database table",
    ) -> str:
        """
        Persist a JSON database table to GitHub (if configured) and local disk.

        Parameters:
            filename: Target JSON file name (e.g., 'students.json').
            data: JSON-serializable Python list or dictionary.
            commit_message: Git commit message recorded on GitHub for this write.

        Returns:
            str: Short confirmation string (including commit SHA if pushed to GitHub).
        """
        # Always write locally first so data is never lost on disk.
        self._write_local_file(filename, data)

        if self.is_github_configured:
            result = self._github_put_file(filename, data, commit_message=commit_message)
            commit_sha = result.get("commit", {}).get("sha", "")[:7]
            return f"Committed to GitHub ({self.github_repo}@{commit_sha})"

        return f"Saved locally to {self._local_path(filename)}"

    def _write_local_file(self, filename: str, data: Any) -> None:
        """
        Atomically write formatted JSON to the local `data/` directory.
        """
        local_file = self._local_path(filename)
        local_file.parent.mkdir(parents=True, exist_ok=True)
        # Write to a temporary sibling file first, then replace atomically.
        tmp_file = local_file.with_suffix(local_file.suffix + ".tmp")
        with tmp_file.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
        tmp_file.replace(local_file)

    def fetch_recent_commits(self, limit: int = 10) -> list[Dict[str, str]]:
        """
        Fetch recent GitHub commits touching the `data/` folder (Cloud DB mode only).

        This lets the UI display real Git-backed database version history!
        """
        if not self.github_repo or "/" not in self.github_repo:
            return []

        url = f"{self.GITHUB_API_BASE}/repos/{self.github_repo}/commits"
        try:
            response = self.session.get(
                url,
                headers=self._headers(),
                params={"path": "data", "sha": self.branch, "per_page": limit},
                timeout=self.timeout_seconds,
            )
            if response.status_code != 200:
                return []
            commits = response.json()
            return [
                {
                    "sha": c.get("sha", "")[:7],
                    "message": c.get("commit", {}).get("message", "").splitlines()[0],
                    "author": c.get("commit", {}).get("author", {}).get("name", "unknown"),
                    "date": c.get("commit", {}).get("author", {}).get("date", ""),
                }
                for c in commits
            ]
        except requests.RequestException:
            return []
