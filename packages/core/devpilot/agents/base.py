"""Shared agent contract, limits, and structured result wrapper."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class AgentResult:
    agent: str
    status: str
    data: dict[str, Any]


class Agent(ABC):
    name: str
    responsibility: str
    max_input_chars = 20_000

    def check_text(self, value: str) -> str:
        if len(value) > self.max_input_chars:
            raise ValueError(f"Input exceeds {self.max_input_chars} characters")
        return value

    @abstractmethod
    def run(self, payload: dict[str, Any]) -> AgentResult:
        """Run one bounded, inspectable responsibility."""
