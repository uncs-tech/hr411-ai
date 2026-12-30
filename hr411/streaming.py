"""SSE streaming for hr411.ai agentic chat.

Port of uncs.ai streaming.py adapted for HR domain.
Yields Server-Sent Events as the agentic loop progresses:
  status, tool_call, tool_result, text_delta, done, error.
"""
from __future__ import annotations

import json
import logging
import time
from typing import AsyncGenerator

import anthropic

from hr411.config import ANTHROPIC_API_KEY, MODEL, ANSWER_MAX_TOKENS, MAX_ITERATIONS
from hr411.agentic_engine import (
    build_system_prompt,
    filter_sensitive_results,
    validate_answer,
    _extract_sources,
    TOTAL_TIMEOUT_SECONDS,
)

logger = logging.getLogger(__name__)


def _sse_event(data: dict) -> str:
    """Format a dict as an SSE event string."""
    return f"data: {json.dumps(data, default=str)}\n\n"


async def stream_agentic_ask(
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
    agent_name: str | None = None,
    agent_supplement: str = "",
) -> AsyncGenerator[str, None]:
    """Async generator that yields SSE events during agentic loop.

    Events:
      {"type": "status", "message": "..."}
      {"type": "agent", "name": "compliance"}
      {"type": "tool_call", "tool": "...", "iteration": N}
      {"type": "tool_result", "tool": "...", "rows": N, "elapsed_ms": N}
      {"type": "text_delta", "content": "..."}
      {"type": "done", "answer": "...", "model": "...", ...}
      {"type": "error", "message": "..."}
    """
    if tenant_config is None:
        tenant_config = {}

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
    start_time = time.time()

    # Signal which agent is handling
    if agent_name:
        yield _sse_event({"type": "agent", "name": agent_name})

    yield _sse_event({"type": "status", "message": "Thinking..."})

    # Build system prompt with caching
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

    try:
        while iterations < MAX_ITERATIONS:
            elapsed = time.time() - start_time
            if elapsed > TOTAL_TIMEOUT_SECONDS:
                yield _sse_event({
                    "type": "error",
                    "message": f"Request timed out after {TOTAL_TIMEOUT_SECONDS}s",
                })
                return

            # Call Claude API
            response = client.messages.create(
                model=MODEL,
                max_tokens=ANSWER_MAX_TOKENS,
                system=system,
                tools=tools,
                messages=messages,
            )

            total_input += response.usage.input_tokens
            total_output += response.usage.output_tokens

            # Log cache performance
            cache_read = getattr(response.usage, "cache_read_input_tokens", 0) or 0
            if cache_read > 0:
                logger.info("Prompt cache HIT: %d tokens", cache_read)

            iterations += 1

            if response.stop_reason == "tool_use":
                tool_results = []

                for block in response.content:
                    if block.type == "tool_use":
                        tool_name = block.name
                        tool_input = block.input

                        # Notify frontend
                        yield _sse_event({
                            "type": "tool_call",
                            "tool": tool_name,
                            "iteration": iterations,
                        })

                        tool_calls_log.append({
                            "tool": tool_name,
                            "input": tool_input,
                            "iteration": iterations,
                        })

                        # Execute
                        tool_start = time.time()
                        result = await execute_tool_fn(
                            tool_name, tool_input, access_level, tenant_id
                        )
                        tool_elapsed = round((time.time() - tool_start) * 1000)

                        # Filter sensitive data
                        result_str = json.dumps(result, default=str)
                        result_str = filter_sensitive_results(result_str, access_level)

                        # Notify frontend
                        row_count = result.get("row_count", 0) if isinstance(result, dict) else 0
                        yield _sse_event({
                            "type": "tool_result",
                            "tool": tool_name,
                            "rows": row_count,
                            "elapsed_ms": tool_elapsed,
                        })

                        tool_results.append({
                            "type": "tool_result",
                            "tool_use_id": block.id,
                            "content": result_str,
                        })

                messages.append({"role": "assistant", "content": response.content})
                messages.append({"role": "user", "content": tool_results})
                continue

            elif response.stop_reason == "end_turn":
                # Extract answer
                answer = ""
                for block in response.content:
                    if hasattr(block, "text"):
                        answer += block.text

                # Validate
                answer = validate_answer(answer, tool_calls_log, messages)

                # Stream answer progressively
                # WHY: Send the full answer as one text_delta for now.
                # Phase 2 can implement true token-level streaming.
                yield _sse_event({
                    "type": "text_delta",
                    "content": answer,
                })

                # Done event with metadata
                yield _sse_event({
                    "type": "done",
                    "answer": answer,
                    "agent": agent_name,
                    "model": MODEL,
                    "iterations": iterations,
                    "tool_calls": len(tool_calls_log),
                    "input_tokens": total_input,
                    "output_tokens": total_output,
                    "elapsed_s": round(time.time() - start_time, 2),
                    "sources": _extract_sources(tool_calls_log),
                })
                return

            else:
                logger.warning("Unexpected stop_reason: %s", response.stop_reason)
                break

        # Loop exhausted
        yield _sse_event({
            "type": "done",
            "answer": "I wasn't able to complete the analysis within the allowed iterations. Please try a more specific question.",
            "model": MODEL,
            "iterations": iterations,
            "input_tokens": total_input,
            "output_tokens": total_output,
            "elapsed_s": round(time.time() - start_time, 2),
            "sources": [],
        })

    except anthropic.APIError as e:
        logger.error("Anthropic API error: %s", e)
        yield _sse_event({"type": "error", "message": f"AI service error: {e.message}"})
    except Exception as e:
        logger.error("Streaming error: %s", e, exc_info=True)
        yield _sse_event({"type": "error", "message": "An unexpected error occurred. Please try again."})
