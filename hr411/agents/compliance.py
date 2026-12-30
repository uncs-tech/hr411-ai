"""Compliance Agent — federal and state employment law specialist."""
from __future__ import annotations

from hr411.agents.base import BaseAgent
from hr411.tools.compliance_tools import TOOLS as COMPLIANCE_TOOLS
from hr411.tools.common_tools import TOOLS as COMMON_TOOLS
from hr411.tools.registry import execute_tool


class ComplianceAgent(BaseAgent):

    @property
    def name(self) -> str:
        return "compliance"

    @property
    def description(self) -> str:
        return "Federal and state employment law questions — FLSA, FMLA, ADA, Title VII, state-specific requirements"

    @property
    def prompt_file(self) -> str:
        return "compliance_agent.md"

    def _build_tools(self) -> list[dict]:
        return COMPLIANCE_TOOLS + COMMON_TOOLS

    async def execute_tool(self, tool_name, tool_input, access_level, tenant_id):
        return await execute_tool(tool_name, tool_input, access_level, tenant_id)

    def validate_response(self, answer: str, tool_calls: list) -> str:
        """Ensure compliance answers include the mandatory disclaimer."""
        disclaimer = (
            "\n\n---\n*This is general HR guidance based on applicable law. "
            "It is not legal advice. For decisions involving termination, "
            "discrimination claims, or regulatory filings, consult an "
            "employment attorney licensed in your state.*"
        )

        # Check if answer already has a disclaimer
        if "not legal advice" not in answer.lower() and "consult an" not in answer.lower():
            answer += disclaimer

        return answer
