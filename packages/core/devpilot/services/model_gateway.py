"""Minimal OpenAI-compatible chat gateway; remote calls are opt-in and credentials stay in env."""

from __future__ import annotations

import os
from typing import Any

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
        return bool(self.base_url and self.model)

    async def complete(self, system: str, user: str, timeout: float = 20.0) -> dict[str, Any]:
        if not self.configured:
            raise ModelNotConfigured(
                "Configure OPENAI_COMPAT_BASE_URL and OPENAI_COMPAT_MODEL to enable model-assisted tasks."
            )
        if not self.base_url.startswith(("https://", "http://localhost", "http://127.0.0.1")):
            raise ValueError(
                "Model provider URL must use HTTPS, or loopback HTTP for a local provider"
            )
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
