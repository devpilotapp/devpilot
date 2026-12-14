"""Read-only GitHub REST API adapter. Never returns or logs the credential."""

from __future__ import annotations

import os
import re
from typing import Any

import httpx

OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


class GitHubResponseError(ValueError):
    """GitHub returned a successful response with an unexpected JSON shape."""


class GitHubClient:
    def __init__(self, token: str | None = None, client: httpx.AsyncClient | None = None):
        self._token = token if token is not None else os.getenv("GITHUB_TOKEN", "")
        self._client = client

    def _validate(self, owner: str, repo: str) -> None:
        if not OWNER_RE.fullmatch(owner) or not REPO_RE.fullmatch(repo) or repo in {".", ".."}:
            raise ValueError("Invalid GitHub owner or repository name")

    async def _get(self, owner: str, repo: str, suffix: str = "") -> Any:
        self._validate(owner, repo)
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        url = f"https://api.github.com/repos/{owner}/{repo}{suffix}"
        if self._client:
            response = await self._client.get(url, headers=headers, timeout=15)
        else:
            async with httpx.AsyncClient(timeout=15) as client:
                response = await client.get(url, headers=headers)
        response.raise_for_status()
        try:
            return response.json()
        except ValueError as exc:
            raise GitHubResponseError("GitHub response is not valid JSON") from exc

    async def repository(self, owner: str, repo: str) -> dict[str, Any]:
        data = await self._get(owner, repo)
        if not isinstance(data, dict):
            raise GitHubResponseError("GitHub repository response must be an object")
        return {
            key: data.get(key)
            for key in (
                "full_name",
                "html_url",
                "description",
                "default_branch",
                "private",
                "stargazers_count",
                "forks_count",
                "open_issues_count",
            )
        }

    async def issues(self, owner: str, repo: str) -> list[dict[str, Any]]:
        data = await self._get(owner, repo, "/issues?state=open&per_page=50")
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise GitHubResponseError("GitHub issues response must be a list of objects")
        return [
            {key: item.get(key) for key in ("number", "title", "state", "html_url", "body")}
            for item in data
            if "pull_request" not in item
        ]

    async def pull_requests(self, owner: str, repo: str) -> list[dict[str, Any]]:
        data = await self._get(owner, repo, "/pulls?state=open&per_page=50")
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise GitHubResponseError("GitHub pull requests response must be a list of objects")
        return [
            {
                "number": item.get("number"),
                "title": item.get("title"),
                "state": item.get("state"),
                "html_url": item.get("html_url"),
                "draft": item.get("draft", False),
            }
            for item in data
        ]
