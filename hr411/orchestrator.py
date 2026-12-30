"""Orchestrator — intent classification and agent routing.

Classifies incoming questions using a fast Haiku call, then routes
to the appropriate specialist agent with its tools and system prompt.
"""
from __future__ import annotations

import logging
import time
from typing import Optional

import anthropic

from hr411.config import ANTHROPIC_API_KEY, MODEL_FAST
from hr411.agents.base import BaseAgent

logger = logging.getLogger(__name__)

# Registry of available agents — populated at startup
_agents: dict[str, BaseAgent] = {}


def register_agent(agent: BaseAgent) -> None:
    """Register a specialist agent."""
    _agents[agent.name] = agent
    logger.info("Agent registered: %s", agent.name)


def get_agent(name: str) -> Optional[BaseAgent]:
    """Get a registered agent by name."""
    return _agents.get(name)


def list_agents() -> list[str]:
    """List registered agent names."""
    return list(_agents.keys())


# ── Intent Classification ──────────────────────────────────────────

_CLASSIFY_PROMPT = """Classify the following HR question into exactly one category.

Categories:
- compliance: Questions about employment law, regulations, legal requirements, FLSA, FMLA, ADA, Title VII, OSHA, workers comp, state labor laws, employer obligations, headcount thresholds, posting requirements, discrimination, harassment law
- policy: Questions about employee handbooks, company policies, writing/generating policies, PTO policies, remote work policies, dress code, social media policy, anti-harassment policy, drug testing policy
- leave: Questions about PTO balances, requesting time off, leave schedules, who is out, vacation days, sick leave, FMLA leave requests, leave conflicts, leave approval
- general: Anything else — greetings, general HR advice, career questions, benefits questions, payroll questions

Respond with ONLY the category name. Nothing else."""


async def classify_intent(question: str) -> str:
    """Classify the intent of an HR question using Haiku.

    WHY: Haiku is ~10x cheaper and ~3x faster than Sonnet. Intent
    classification is a simple task that doesn't need heavy reasoning.
    Cost: ~$0.001 per classification.
    """
    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    try:
        start = time.time()
        response = client.messages.create(
            model=MODEL_FAST,
            max_tokens=20,
            system=_CLASSIFY_PROMPT,
            messages=[{"role": "user", "content": question}],
        )

        intent = response.content[0].text.strip().lower()
        elapsed = round((time.time() - start) * 1000)

        # Validate the response is a known category
        valid = {"compliance", "policy", "leave", "general"}
        if intent not in valid:
            logger.warning("Unknown intent '%s' for question: %s", intent, question[:80])
            intent = "general"

        logger.info("Intent classified: %s (%.0fms)", intent, elapsed)
        return intent

    except Exception as e:
        logger.error("Intent classification failed: %s", e)
        return "general"


async def route(
    question: str,
    *,
    access_level: int = 1,
    tenant_id: str = "",
    tenant_config: dict | None = None,
) -> dict:
    """Classify intent and return the appropriate agent context.

    Returns dict with:
      agent_name: str (or None for general)
      tools: list[dict] (Anthropic tool definitions)
      agent_supplement: str (specialist system prompt)
    """
    intent = await classify_intent(question)

    agent = _agents.get(intent)
    if agent:
        return {
            "agent_name": agent.name,
            "tools": agent.get_tools(access_level),
            "agent_supplement": agent.get_system_prompt(),
        }

    # General — combine tools from all agents
    all_tools = []
    seen_names = set()
    for a in _agents.values():
        for tool in a.get_tools(access_level):
            if tool["name"] not in seen_names:
                all_tools.append(tool)
                seen_names.add(tool["name"])

    return {
        "agent_name": None,
        "tools": all_tools,
        "agent_supplement": "",
    }
