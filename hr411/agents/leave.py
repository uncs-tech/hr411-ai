"""Leave Agent — PTO and leave management specialist."""
from __future__ import annotations

from hr411.agents.base import BaseAgent
from hr411.tools.leave_tools import TOOLS as LEAVE_TOOLS
from hr411.tools.common_tools import TOOLS as COMMON_TOOLS
from hr411.tools.registry import execute_tool


class LeaveAgent(BaseAgent):

    @property
    def name(self) -> str:
        return "leave"

    @property
    def description(self) -> str:
        return "PTO balances, leave requests, conflict checking, leave policy interpretation"

    @property
    def prompt_file(self) -> str:
        return "leave_agent.md"

    def _build_tools(self) -> list[dict]:
        return LEAVE_TOOLS + COMMON_TOOLS

    async def execute_tool(self, tool_name, tool_input, access_level, tenant_id):
        return await execute_tool(tool_name, tool_input, access_level, tenant_id)

    def get_tools(self, access_level: int = 1) -> list[dict]:
        """Leave tools with access-level gating.

        L1+: All read tools + submit_pto_request (own PTO only)
        L2+: All tools (can view team leave)
        """
        tools = self._build_tools()
        # All leave tools available to L1+ — the handler enforces
        # that L1 users can only request their own PTO.
        return tools
