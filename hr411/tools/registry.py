"""Tool registry — central dispatch for all HR tools.

Each specialist agent registers its tools. The orchestrator uses this
to build the tools array for the Claude API call.
"""
from __future__ import annotations

import logging
from typing import Any, Callable, Awaitable

logger = logging.getLogger(__name__)

# Global tool handler registry: tool_name -> async handler function
_handlers: dict[str, Callable[..., Awaitable[dict]]] = {}


def register(name: str):
    """Decorator to register a tool handler.

    Usage:
        @register("search_federal_law")
        async def search_federal_law(tool_input, access_level, tenant_id):
            ...
    """
    def decorator(fn):
        _handlers[name] = fn
        return fn
    return decorator


async def execute_tool(
    tool_name: str,
    tool_input: dict,
    access_level: int,
    tenant_id: str,
) -> dict:
    """Execute a registered tool by name.

    Returns the tool's result dict. If the tool is not found, returns
    an error dict.
    """
    handler = _handlers.get(tool_name)
    if not handler:
        logger.warning("Unknown tool: %s", tool_name)
        return {"error": f"Unknown tool: {tool_name}"}

    try:
        result = await handler(tool_input, access_level, tenant_id)
        return result
    except Exception as e:
        logger.error("Tool %s failed: %s", tool_name, e, exc_info=True)
        return {"error": f"Tool execution failed: {e}"}


def list_tools() -> list[str]:
    """List all registered tool names."""
    return list(_handlers.keys())
