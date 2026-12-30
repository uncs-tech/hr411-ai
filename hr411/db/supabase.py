"""Supabase client wrapper with tenant isolation.

WHY: Every query must be scoped by tenant_id. This module enforces that
at the application layer (defense-in-depth alongside Supabase RLS).
"""
from __future__ import annotations

import logging
from typing import Any, Optional

from supabase import create_client, Client

from hr411.config import SUPABASE_URL, SUPABASE_SERVICE_KEY

logger = logging.getLogger(__name__)

_client: Optional[Client] = None


def get_client() -> Client:
    """Singleton Supabase client using service role key.

    WHY: Service role bypasses RLS — we enforce tenant isolation in
    application code. This gives us full control over access patterns
    while keeping RLS as a safety net.
    """
    global _client
    if _client is None:
        if not SUPABASE_URL or not SUPABASE_SERVICE_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_SERVICE_KEY are required")
        _client = create_client(SUPABASE_URL, SUPABASE_SERVICE_KEY)
        logger.info("Supabase client initialized: %s", SUPABASE_URL)
    return _client


def query(
    table: str,
    tenant_id: str,
    *,
    select: str = "*",
    filters: Optional[dict[str, Any]] = None,
    order: Optional[str] = None,
    limit: int = 100,
) -> list[dict]:
    """Query a table with mandatory tenant isolation.

    Args:
        table: Table name.
        tenant_id: Required tenant UUID.
        select: Columns to select (default "*").
        filters: Additional filters as {column: value}.
        order: Column to order by (prefix with - for desc).
        limit: Max rows (default 100).
    """
    client = get_client()
    q = client.table(table).select(select).eq("tenant_id", tenant_id).limit(limit)

    if filters:
        for col, val in filters.items():
            q = q.eq(col, val)

    if order:
        if order.startswith("-"):
            q = q.order(order[1:], desc=True)
        else:
            q = q.order(order)

    result = q.execute()
    return result.data


def insert(table: str, data: dict, tenant_id: str) -> dict:
    """Insert a row with mandatory tenant_id injection."""
    client = get_client()
    data["tenant_id"] = tenant_id
    result = client.table(table).insert(data).execute()
    return result.data[0] if result.data else {}


def update(
    table: str,
    row_id: str,
    data: dict,
    tenant_id: str,
) -> dict:
    """Update a row, scoped by tenant_id for safety."""
    client = get_client()
    result = (
        client.table(table)
        .update(data)
        .eq("id", row_id)
        .eq("tenant_id", tenant_id)
        .execute()
    )
    return result.data[0] if result.data else {}


def delete(table: str, row_id: str, tenant_id: str) -> bool:
    """Delete a row, scoped by tenant_id."""
    client = get_client()
    result = (
        client.table(table)
        .delete()
        .eq("id", row_id)
        .eq("tenant_id", tenant_id)
        .execute()
    )
    return bool(result.data)


def upsert(table: str, data: dict, tenant_id: str) -> dict:
    """Upsert a row with mandatory tenant_id injection."""
    client = get_client()
    data["tenant_id"] = tenant_id
    result = client.table(table).upsert(data).execute()
    return result.data[0] if result.data else {}


def rpc(function_name: str, params: dict) -> Any:
    """Call a Supabase RPC function (not tenant-scoped — caller must handle)."""
    client = get_client()
    result = client.rpc(function_name, params).execute()
    return result.data
