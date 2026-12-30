"""Policy Agent — employee handbook and policy generation specialist."""
from __future__ import annotations

from hr411.agents.base import BaseAgent
from hr411.tools.policy_tools import TOOLS as POLICY_TOOLS
from hr411.tools.common_tools import TOOLS as COMMON_TOOLS
from hr411.tools.registry import execute_tool


class PolicyAgent(BaseAgent):

    @property
    def name(self) -> str:
        return "policy"

    @property
    def description(self) -> str:
        return "Employee handbook generation, policy templates, required policies by state"

    @property
    def prompt_file(self) -> str:
        return "policy_agent.md"

    def _build_tools(self) -> list[dict]:
        return POLICY_TOOLS + COMMON_TOOLS

    async def execute_tool(self, tool_name, tool_input, access_level, tenant_id):
        return await execute_tool(tool_name, tool_input, access_level, tenant_id)
