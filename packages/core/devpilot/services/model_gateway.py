"""Minimal OpenAI-compatible chat gateway; remote calls are opt-in and credentials stay in env."""

from __future__ import annotations

import ipaddress
import os
from typing import Any
from urllib.parse import urlsplit

import httpx


class ModelNotConfigured(RuntimeError):
    pass


class OpenAICompatibleGateway:
    def __init__(
        self, base_url: str | None = None, api_key: str | None = None, model: str | None = None
    ):
        self.base_url = (
            base_url if base_url is not None else os.getenv("OPENAI_COMPAT_BASE_URL", "")
        ).rstrip("/")
        self.api_key = api_key if api_key is not None else os.getenv("OPENAI_COMPAT_API_KEY", "")
        self.model = model if model is not None else os.getenv("OPENAI_COMPAT_MODEL", "")

    @property
    def configured(self) -> bool:
        if not self.base_url or not self.model:
            return False
        try:
            self._validate_base_url()
        except ValueError:
            return False
        return True

    def _validate_base_url(self) -> None:
        try:
            parsed = urlsplit(self.base_url)
            hostname = parsed.hostname
            _ = parsed.port  # Accessing port validates malformed port values.
        except ValueError as exc:
            raise ValueError("Model provider URL is invalid") from exc

        has_credentials = parsed.username is not None or parsed.password is not None
        if not hostname or has_credentials or parsed.query or parsed.fragment:
            raise ValueError(
                "Model provider URL must be a base URL without credentials or query data"
            )

        if parsed.scheme == "https":
            return
        if parsed.scheme == "http":
            is_loopback = hostname == "localhost"
            if not is_loopback:
                try:
                    is_loopback = ipaddress.ip_address(hostname).is_loopback
                except ValueError:
                    is_loopback = False
            if is_loopback:
                return

        raise ValueError("Model provider URL must use HTTPS, or loopback HTTP for a local provider")

    async def complete(self, system: str, user: str, timeout: float = 20.0) -> dict[str, Any]:
        if not self.base_url or not self.model:
            raise ModelNotConfigured(
                "Configure OPENAI_COMPAT_BASE_URL and OPENAI_COMPAT_MODEL to enable model-assisted tasks."
            )
        self._validate_base_url()
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": 0.1,
        }
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions", headers=headers, json=payload
            )
            response.raise_for_status()
            data = response.json()
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ValueError("Model provider returned an unsupported response shape") from exc
        return {"model": data.get("model", self.model), "content": str(content)}
