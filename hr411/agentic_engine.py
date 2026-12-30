"""Agentic tool-use loop for hr411.ai.

Port of uncs.ai agentic_engine.py adapted for HR domain.
Multi-turn reasoning: the model calls tools iteratively until it has
a verified answer with proper citations and disclaimers.
"""
from __future__ import annotations

import json
import logging
import re
import time
from pathlib import Path
from typing import Any, Optional

import anthropic

from hr411.config import ANTHROPIC_API_KEY, MODEL, ANSWER_MAX_TOKENS, MAX_ITERATIONS

logger = logging.getLogger(__name__)

# ── Budget constants ────────────────────────────────────────────────
TOOL_TIMEOUT_SECONDS = 15  # WHY: HR tools are lightweight (knowledge lookups, portal API). 15s is generous.
TOTAL_TIMEOUT_SECONDS = 60  # WHY: 60s total cap for HR queries. Simpler than UNCS multi-source.
MAX_INPUT_TOKENS = 100_000  # WHY: HR queries use less context than UNCS. 100K is ample.

# ── Post-query result filtering (defense-in-depth) ──────────────────
# WHY: Strip sensitive HR data from tool results before Claude sees them.
# SSN, salary, DOB are especially critical in HR context.

_SENSITIVE_PATTERNS = re.compile(
    r'"(?:salary|base_salary|annual_salary|compensation|commission_rate|'
    r'bonus_amount|pay_rate|hourly_rate|ssn|social_security|'
    r'bank_account|routing_number|direct_deposit|dob|date_of_birth|'
    r'api_key|secret_key|password_hash|token)"\s*:\s*"[^"]*"',
    re.IGNORECASE,
)
_SSN_PATTERN = re.compile(r'\b\d{3}-\d{2}-\d{4}\b')
_DOB_PATTERN = re.compile(r'"(?:dob|date_of_birth)"\s*:\s*"\d{4}-\d{2}-\d{2}"', re.IGNORECASE)


def filter_sensitive_results(result_str: str, access_level: int) -> str:
    """Strip sensitive data patterns from tool results.

    L3+ (HR Admin) can see salary/comp data for their tenant.
    SSN is ALWAYS redacted regardless of level.
    """
    # WHY: Always strip SSN — no access level should see raw SSNs in chat
    result_str = _SSN_PATTERN.sub('"***-**-****"', result_str)

    if access_level < 3:
        result_str = _SENSITIVE_PATTERNS.sub('"[REDACTED]"', result_str)
        result_str = _DOB_PATTERN.sub('"[REDACTED]"', result_str)

    return result_str


# ── Canon prompt ────────────────────────────────────────────────────
_CANON_PATH = Path(__file__).parent / "prompts" / "canon.md"
_canon_text: str = ""


def load_canon() -> str:
    """Load the HR canon prompt from disk."""
    global _canon_text
    try:
        _canon_text = _CANON_PATH.read_text(encoding="utf-8")
        logger.info("Canon loaded: %d chars", len(_canon_text))
    except FileNotFoundError:
        logger.warning("Canon file not found at %s", _CANON_PATH)
        _canon_text = ""
    return _canon_text


def _get_canon() -> str:
    if not _canon_text:
        load_canon()
    return _canon_text


# ── System prompt builder ───────────────────────────────────────────

def build_system_prompt(
    access_level: int,
    user_name: str,
    user_email: str,
    tenant_config: dict,
    agent_supplement: str = "",
) -> list[dict]:
    """Build the system prompt with prompt caching.

    Returns a list of content blocks for the Claude API system parameter.
    Static canon is cached; dynamic context (user, tenant, agent) is not.

    WHY: Prompt caching saves ~90% on the static prefix (~10K tokens for HR).
    """
    canon = _get_canon()

    # Static block (cached for 5 minutes by Claude API)
    static_prompt = canon

    # Dynamic block (changes per request)
    dynamic_parts = [
        f"\n## Current Session Context",
        f"- User: {user_name} ({user_email})",
        f"- Access Level: L{access_level}",
        f"- Tenant: {tenant_config.get('tenant_name', 'Unknown')}",
        f"- Primary State: {tenant_config.get('state', 'FL')}",
        f"- Employee Count: {tenant_config.get('employee_count', 0)}",
        f"- Industry: {tenant_config.get('industry', 'general')}",
        f"- Date: {time.strftime('%Y-%m-%d')}",
    ]

    if agent_supplement:
        dynamic_parts.append(f"\n## Specialist Agent Instructions\n{agent_supplement}")

    dynamic_prompt = "\n".join(dynamic_parts)

    return [
        {
            "type": "text",
            "text": static_prompt,
            "cache_control": {"type": "ephemeral"},
        },
        {
            "type": "text",
            "text": dynamic_prompt,
        },
    ]


# ── Answer validation ──────────────────────────────────────────────
# WHY: Code-level hallucination guard. Cross-references numbers in the
# answer against numbers from tool results. Fabricated legal citations
# are especially dangerous in HR — wrong compliance advice = liability.

_NUMBER_PATTERN = re.compile(r"(?<!\d[-/])\b\d[\d,]*\.?\d*\b(?![-/]\d)")
_TRIVIAL_THRESHOLD = 10


def _extract_numbers(text: str) -> set[str]:
    """Extract non-trivial numeric strings from text."""
    raw = _NUMBER_PATTERN.findall(text)
    result = set()
    for n in raw:
        cleaned = n.replace(",", "")
        try:
            if float(cleaned) >= _TRIVIAL_THRESHOLD:
                result.add(cleaned)
        except ValueError:
            continue
    return result


def _extract_tool_numbers(messages: list) -> set[str]:
    """Extract all numbers that appeared in tool results."""
    all_numbers = set()
    for msg in messages:
        if msg.get("role") != "user":
            continue
        content = msg.get("content", [])
        if not isinstance(content, list):
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "tool_result":
                text = str(block.get("content", ""))
                for n in _NUMBER_PATTERN.findall(text):
                    cleaned = n.replace(",", "")
                    try:
                        if float(cleaned) >= _TRIVIAL_THRESHOLD:
                            all_numbers.add(cleaned)
                    except ValueError:
                        continue
    return all_numbers


def validate_answer(
    answer: str,
    tool_calls_log: list,
    messages: list,
) -> str:
    """Validate answer against tool results. Append warnings if needed."""
    if not tool_calls_log:
        return answer

    answer_nums = _extract_numbers(answer)
    tool_nums = _extract_tool_numbers(messages)

    if not answer_nums:
        return answer

    unverified = set()
    for num in answer_nums:
        if num not in tool_nums:
            # Allow approximate matches (rounding)
            num_f = float(num)
            if not any(abs(num_f - float(t)) / max(float(t), 1) < 0.05 for t in tool_nums if t):
                unverified.add(num)

    if len(unverified) >= 3:
        answer += (
            "\n\n> **Data verification note:** Some figures in this response "
            "could not be directly verified against tool results. Please verify "
            "critical numbers independently."
        )

    return answer


# ── Core agentic loop ──────────────────────────────────────────────

async def agentic_ask(
    question: str,
    *,
    tools: list[dict],
    execute_tool_fn,
    access_level: int = 1,
    user_name: str = "",
    user_email: str = "",
    tenant_id: str = "",
    tenant_config: dict | None = None,
    history: list[dict] | None = None,
    agent_supplement: str = "",
) -> dict:
    """Run the agentic tool-use loop (non-streaming).

    Returns dict with: answer, agent_used, tool_calls, model, iterations,
    input_tokens, output_tokens, elapsed_s, sources.
    """
    if tenant_config is None:
        tenant_config = {}

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    start_time = time.time()

    # Build system prompt
    system = build_system_prompt(
        access_level, user_name, user_email, tenant_config, agent_supplement
    )

    # Build messages
    messages = list(history or [])
    messages.append({"role": "user", "content": question})

    tool_calls_log = []
    total_input = 0
    total_output = 0
    iterations = 0

    while iterations < MAX_ITERATIONS:
        elapsed = time.time() - start_time
        if elapsed > TOTAL_TIMEOUT_SECONDS:
            logger.warning("Agentic loop timed out at %.1fs", elapsed)
            break

        # Call Claude
        response = client.messages.create(
            model=MODEL,
            max_tokens=ANSWER_MAX_TOKENS,
            system=system,
            tools=tools,
            messages=messages,
        )

        total_input += response.usage.input_tokens
        total_output += response.usage.output_tokens
        iterations += 1

        if response.stop_reason == "tool_use":
            # Execute tool calls
            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_name = block.name
                    tool_input = block.input

                    tool_calls_log.append({
                        "tool": tool_name,
                        "input": tool_input,
                        "iteration": iterations,
                    })

                    # Execute the tool
                    result = await execute_tool_fn(
                        tool_name, tool_input, access_level, tenant_id
                    )

                    # Filter sensitive data
                    result_str = json.dumps(result, default=str)
                    result_str = filter_sensitive_results(result_str, access_level)

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result_str,
                    })

            # Append assistant response + tool results
            messages.append({"role": "assistant", "content": response.content})
            messages.append({"role": "user", "content": tool_results})
            continue

        elif response.stop_reason == "end_turn":
            # Extract answer text
            answer = ""
            for block in response.content:
                if hasattr(block, "text"):
                    answer += block.text

            # Validate answer
            answer = validate_answer(answer, tool_calls_log, messages)

            return {
                "answer": answer,
                "tool_calls": tool_calls_log,
                "model": MODEL,
                "iterations": iterations,
                "input_tokens": total_input,
                "output_tokens": total_output,
                "elapsed_s": round(time.time() - start_time, 2),
                "sources": _extract_sources(tool_calls_log),
            }

        else:
            logger.warning("Unexpected stop_reason: %s", response.stop_reason)
            break

    # Fallback if loop exhausted
    return {
        "answer": "I wasn't able to complete the analysis within the allowed iterations. Please try rephrasing your question.",
        "tool_calls": tool_calls_log,
        "model": MODEL,
        "iterations": iterations,
        "input_tokens": total_input,
        "output_tokens": total_output,
        "elapsed_s": round(time.time() - start_time, 2),
        "sources": _extract_sources(tool_calls_log),
    }


def _extract_sources(tool_calls_log: list) -> list[str]:
    """Extract unique source labels from tool calls."""
    _TOOL_SOURCES = {
        "search_federal_law": "Federal Employment Law",
        "search_state_law": "State Employment Law",
        "get_compliance_checklist": "Compliance Requirements",
        "check_requirement": "Compliance Requirements",
        "get_handbook_template": "Policy Templates",
        "generate_policy_section": "Policy Generator",
        "list_required_policies": "State Policy Requirements",
        "get_state_requirements": "State Employment Law",
        "check_pto_balance": "Employee Portal (Leave)",
        "submit_pto_request": "Employee Portal (Leave)",
        "get_leave_conflicts": "Employee Portal (Leave)",
        "list_upcoming_leave": "Employee Portal (Leave)",
        "get_leave_policy": "Company Leave Policy",
        "query_hr_data": "HR Database",
        "get_table_schema": "Database Schema",
    }

    sources = []
    seen = set()
    for call in tool_calls_log:
        label = _TOOL_SOURCES.get(call["tool"], call["tool"])
        if label not in seen:
            sources.append(label)
            seen.add(label)
    return sources
