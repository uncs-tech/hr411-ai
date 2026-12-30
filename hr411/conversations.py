"""Conversation storage for hr411.ai.

Port of uncs.ai conversations.py adapted for Supabase + multi-tenant.
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

from hr411.db import supabase as db

logger = logging.getLogger(__name__)


def _new_id() -> str:
    return str(uuid.uuid4())


async def create_conversation(
    tenant_id: str,
    user_email: str,
    title: str = "New conversation",
) -> dict:
    """Create a new conversation."""
    conv_id = _new_id()
    now = datetime.now(timezone.utc).isoformat()

    client = db.get_client()
    result = client.table("conversations").insert({
        "id": conv_id,
        "tenant_id": tenant_id,
        "user_email": user_email,
        "title": title,
        "created_at": now,
        "updated_at": now,
    }).execute()

    return result.data[0] if result.data else {"id": conv_id}


async def get_conversation(
    conversation_id: str,
    tenant_id: str,
) -> Optional[dict]:
    """Get a conversation with its messages."""
    client = db.get_client()

    # Get conversation
    conv_result = (
        client.table("conversations")
        .select("*")
        .eq("id", conversation_id)
        .eq("tenant_id", tenant_id)
        .limit(1)
        .execute()
    )

    if not conv_result.data:
        return None

    conv = conv_result.data[0]

    # Get messages
    msg_result = (
        client.table("messages")
        .select("*")
        .eq("conversation_id", conversation_id)
        .eq("tenant_id", tenant_id)
        .order("created_at")
        .execute()
    )

    conv["messages"] = msg_result.data
    return conv


async def list_conversations(
    tenant_id: str,
    user_email: str,
    *,
    include_archived: bool = False,
    limit: int = 50,
) -> list[dict]:
    """List conversations for a user."""
    client = db.get_client()
    q = (
        client.table("conversations")
        .select("id, title, is_archived, created_at, updated_at")
        .eq("tenant_id", tenant_id)
        .eq("user_email", user_email)
        .order("updated_at", desc=True)
        .limit(limit)
    )

    if not include_archived:
        q = q.eq("is_archived", False)

    result = q.execute()
    return result.data


async def add_message(
    conversation_id: str,
    tenant_id: str,
    role: str,
    content: str,
    *,
    agent_used: Optional[str] = None,
    sql_query: Optional[str] = None,
    model_used: Optional[str] = None,
    input_tokens: Optional[int] = None,
    output_tokens: Optional[int] = None,
) -> dict:
    """Add a message to a conversation."""
    client = db.get_client()

    msg_data = {
        "conversation_id": conversation_id,
        "tenant_id": tenant_id,
        "role": role,
        "content": content,
        "agent_used": agent_used,
        "sql_query": sql_query,
        "model_used": model_used,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }

    result = client.table("messages").insert(msg_data).execute()

    # Update conversation timestamp
    client.table("conversations").update({
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", conversation_id).eq("tenant_id", tenant_id).execute()

    return result.data[0] if result.data else {}


async def rename_conversation(
    conversation_id: str,
    tenant_id: str,
    title: str,
) -> None:
    """Rename a conversation."""
    client = db.get_client()
    client.table("conversations").update({
        "title": title,
    }).eq("id", conversation_id).eq("tenant_id", tenant_id).execute()


async def archive_conversation(
    conversation_id: str,
    tenant_id: str,
) -> None:
    """Archive a conversation (soft delete)."""
    client = db.get_client()
    client.table("conversations").update({
        "is_archived": True,
    }).eq("id", conversation_id).eq("tenant_id", tenant_id).execute()


async def delete_conversation(
    conversation_id: str,
    tenant_id: str,
) -> None:
    """Hard delete a conversation and its messages."""
    client = db.get_client()
    # Messages cascade-delete via FK
    client.table("conversations").delete().eq(
        "id", conversation_id
    ).eq("tenant_id", tenant_id).execute()


async def auto_title(
    conversation_id: str,
    tenant_id: str,
    first_message: str,
) -> str:
    """Generate a title from the first message.

    WHY: Simple truncation for now. Phase 2 can use Claude to generate
    a smarter title like uncs.ai does.
    """
    # Clean and truncate
    title = first_message.strip()
    if len(title) > 80:
        title = title[:77] + "..."

    # Remove newlines
    title = title.replace("\n", " ").replace("\r", "")

    await rename_conversation(conversation_id, tenant_id, title)
    return title


async def set_feedback(
    message_id: str,
    tenant_id: str,
    feedback: str,  # 'up' or 'down'
) -> None:
    """Set feedback on a message."""
    client = db.get_client()
    client.table("messages").update({
        "feedback": feedback,
    }).eq("id", message_id).eq("tenant_id", tenant_id).execute()


async def get_history_for_chat(
    conversation_id: str,
    tenant_id: str,
    *,
    max_messages: int = 20,
) -> list[dict]:
    """Get conversation history formatted for Claude API messages array.

    Returns list of {"role": "user"|"assistant", "content": "..."}.
    WHY: Limit to last 20 messages to control token usage. HR queries
    rarely need more context than the last few exchanges.
    """
    client = db.get_client()
    result = (
        client.table("messages")
        .select("role, content")
        .eq("conversation_id", conversation_id)
        .eq("tenant_id", tenant_id)
        .order("created_at", desc=True)
        .limit(max_messages)
        .execute()
    )

    # Reverse to chronological order
    messages = list(reversed(result.data))
    return [{"role": m["role"], "content": m["content"]} for m in messages]
