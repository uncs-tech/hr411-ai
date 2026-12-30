"""Base class for specialist HR agents."""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

_PROMPTS_DIR = Path(__file__).parent.parent / "prompts"


class BaseAgent(ABC):
    """Abstract base for specialist HR agents.

    Each agent provides:
    - A name and description
    - A specialist system prompt supplement
    - A list of tools with Anthropic schema
    - An execute_tool dispatcher
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Agent identifier (e.g., 'compliance', 'policy', 'leave')."""
        ...

    @property
    @abstractmethod
    def description(self) -> str:
        """Human-readable description of what this agent does."""
        ...

    @property
    @abstractmethod
    def prompt_file(self) -> str:
        """Filename of the specialist prompt in prompts/ directory."""
        ...

    @abstractmethod
    def _build_tools(self) -> list[dict]:
        """Return the full list of Anthropic tool definitions for this agent."""
        ...

    @abstractmethod
    async def execute_tool(
        self,
        tool_name: str,
        tool_input: dict,
        access_level: int,
        tenant_id: str,
    ) -> dict:
        """Execute a tool call and return the result."""
        ...

    def get_tools(self, access_level: int = 1) -> list[dict]:
        """Get tools filtered by access level.

        Default: all tools available at all levels.
        Override in subclass for level-gated tools.
        """
        return self._build_tools()

    def get_system_prompt(self) -> str:
        """Load the specialist system prompt from file."""
        path = _PROMPTS_DIR / self.prompt_file
        try:
            return path.read_text(encoding="utf-8")
        except FileNotFoundError:
            logger.warning("Agent prompt not found: %s", path)
            return ""

    def validate_response(self, answer: str, tool_calls: list) -> str:
        """Post-process the agent's answer. Override for domain-specific checks.

        Default: return as-is.
        """
        return answer
