"""Tenant management for hr411.ai multi-tenant platform."""
from __future__ import annotations

import logging
from typing import Optional

from hr411.db import supabase as db

logger = logging.getLogger(__name__)


async def create_tenant(
    name: str,
    domain: str,
    state: str = "FL",
    *,
    industry: Optional[str] = None,
    employee_count: int = 0,
    auth_provider: str = "azure_ad",
    auth_tenant_id: Optional[str] = None,
    portal_url: Optional[str] = None,
) -> dict:
    """Create a new tenant (client company)."""
    client = db.get_client()
    data = {
        "name": name,
        "domain": domain,
        "state": state,
        "industry": industry,
        "employee_count": employee_count,
        "auth_provider": auth_provider,
        "auth_tenant_id": auth_tenant_id,
        "portal_url": portal_url,
    }
    result = client.table("tenants").insert(data).execute()
    tenant = result.data[0] if result.data else {}
    logger.info("Tenant created: %s (domain=%s)", name, domain)
    return tenant


async def get_tenant(tenant_id: str) -> Optional[dict]:
    """Get a tenant by ID."""
    client = db.get_client()
    result = client.table("tenants").select("*").eq("id", tenant_id).limit(1).execute()
    return result.data[0] if result.data else None


async def get_tenant_by_domain(domain: str) -> Optional[dict]:
    """Get a tenant by domain slug."""
    client = db.get_client()
    result = client.table("tenants").select("*").eq("domain", domain).limit(1).execute()
    return result.data[0] if result.data else None


async def list_tenants() -> list[dict]:
    """List all tenants."""
    client = db.get_client()
    result = client.table("tenants").select("*").order("name").execute()
    return result.data


async def update_tenant(tenant_id: str, data: dict) -> dict:
    """Update tenant fields."""
    client = db.get_client()
    result = client.table("tenants").update(data).eq("id", tenant_id).execute()
    return result.data[0] if result.data else {}


async def add_member(
    tenant_id: str,
    email: str,
    name: str,
    role: str = "employee",
    access_level: int = 1,
) -> dict:
    """Add a member to a tenant."""
    client = db.get_client()
    data = {
        "tenant_id": tenant_id,
        "email": email.lower(),
        "name": name,
        "role": role,
        "access_level": access_level,
    }
    result = client.table("tenant_members").upsert(data).execute()
    member = result.data[0] if result.data else {}
    logger.info("Member added: %s to tenant %s (role=%s)", email, tenant_id, role)
    return member


async def remove_member(tenant_id: str, email: str) -> bool:
    """Deactivate a member (soft delete)."""
    client = db.get_client()
    result = (
        client.table("tenant_members")
        .update({"is_active": False})
        .eq("tenant_id", tenant_id)
        .eq("email", email.lower())
        .execute()
    )
    return bool(result.data)


async def list_members(tenant_id: str, active_only: bool = True) -> list[dict]:
    """List members of a tenant."""
    client = db.get_client()
    q = client.table("tenant_members").select("*").eq("tenant_id", tenant_id)
    if active_only:
        q = q.eq("is_active", True)
    result = q.order("name").execute()
    return result.data


async def get_tenant_config(tenant_id: str) -> dict:
    """Get tenant configuration for agent context injection.

    Returns the fields agents need: state, industry, employee_count, portal_url.
    """
    tenant = await get_tenant(tenant_id)
    if not tenant:
        return {}

    return {
        "tenant_id": tenant["id"],
        "tenant_name": tenant["name"],
        "state": tenant["state"],
        "industry": tenant.get("industry", "general"),
        "employee_count": tenant["employee_count"],
        "portal_url": tenant.get("portal_url", ""),
    }
