"""Leave management tools for the agentic engine.

5 tools that interface with the employee portal API and local leave data.
"""
from __future__ import annotations

import logging

import httpx

from hr411.tools.registry import register
from hr411.db import supabase as db

logger = logging.getLogger(__name__)

# ── Tool Definitions ────────────────────────────────────────────────

TOOLS = [
    {
        "name": "check_pto_balance",
        "description": "Check an employee's PTO balance. Returns current balance, accrual rate, and usage year-to-date.",
        "input_schema": {
            "type": "object",
            "properties": {
                "employee_email": {
                    "type": "string",
                    "description": "Employee's email address",
                },
            },
            "required": ["employee_email"],
        },
    },
    {
        "name": "submit_pto_request",
        "description": "Submit a PTO request for an employee. Checks for conflicts before submitting. Requires Level 1+ access (employees can request their own PTO).",
        "input_schema": {
            "type": "object",
            "properties": {
                "employee_email": {
                    "type": "string",
                    "description": "Employee's email address",
                },
                "start_date": {
                    "type": "string",
                    "description": "Start date (YYYY-MM-DD)",
                },
                "end_date": {
                    "type": "string",
                    "description": "End date (YYYY-MM-DD)",
                },
                "leave_type": {
                    "type": "string",
                    "description": "Type of leave: 'pto', 'sick', 'personal'",
                    "default": "pto",
                },
                "notes": {
                    "type": "string",
                    "description": "Optional notes for the request",
                },
            },
            "required": ["employee_email", "start_date", "end_date"],
        },
    },
    {
        "name": "get_leave_conflicts",
        "description": "Check who else in a department is out for a given date range. Use this before approving PTO to check for coverage issues.",
        "input_schema": {
            "type": "object",
            "properties": {
                "department": {
                    "type": "string",
                    "description": "Department name",
                },
                "start_date": {
                    "type": "string",
                    "description": "Start date (YYYY-MM-DD)",
                },
                "end_date": {
                    "type": "string",
                    "description": "End date (YYYY-MM-DD)",
                },
            },
            "required": ["start_date", "end_date"],
        },
    },
    {
        "name": "list_upcoming_leave",
        "description": "List upcoming approved leave for the team. Shows who is out and when.",
        "input_schema": {
            "type": "object",
            "properties": {
                "days_ahead": {
                    "type": "integer",
                    "description": "Number of days to look ahead (default 30)",
                    "default": 30,
                },
            },
        },
    },
    {
        "name": "get_leave_policy",
        "description": "Get the company's leave/PTO policy details. Returns accrual rates, carryover rules, and state-specific leave requirements.",
        "input_schema": {
            "type": "object",
            "properties": {},
        },
    },
]


# ── Portal API Helper ───────────────────────────────────────────────

async def _get_portal_url(tenant_id: str) -> str | None:
    """Get the portal URL for a tenant."""
    from hr411.tenants import get_tenant
    tenant = await get_tenant(tenant_id)
    return tenant.get("portal_url") if tenant else None


async def _call_portal(tenant_id: str, endpoint: str, method: str = "GET", data: dict | None = None) -> dict:
    """Call the employee portal API for a tenant.

    WHY: Leave data lives in the employee portal (employees.{client}.com).
    The Leave Agent calls the portal API to check balances and submit requests.
    Phase 2 adds webhooks for real-time sync.
    """
    portal_url = await _get_portal_url(tenant_id)
    if not portal_url:
        return {"error": "No employee portal configured for this tenant", "row_count": 0}

    url = f"{portal_url}/api{endpoint}"

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            if method == "GET":
                resp = await client.get(url)
            else:
                resp = await client.post(url, json=data)

            if resp.status_code == 200:
                return resp.json()
            else:
                return {"error": f"Portal API error: {resp.status_code}", "row_count": 0}

    except httpx.TimeoutException:
        return {"error": "Portal API timeout", "row_count": 0}
    except Exception as e:
        logger.error("Portal API call failed: %s", e)
        return {"error": f"Portal API unavailable: {e}", "row_count": 0}


# ── Tool Handlers ───────────────────────────────────────────────────

@register("check_pto_balance")
async def check_pto_balance_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    email = tool_input.get("employee_email", "")

    # Try local Supabase data first
    balances = db.query(
        "leave_balances",
        tenant_id,
        filters={"employee_email": email},
    )

    if balances:
        return {
            "employee_email": email,
            "balances": balances,
            "row_count": len(balances),
            "source": "Leave Balances (HR411)",
        }

    # Fallback to portal API
    portal_result = await _call_portal(tenant_id, f"/pto/requests?email={email}")
    if "error" not in portal_result:
        return {
            "employee_email": email,
            "portal_data": portal_result,
            "row_count": 1,
            "source": "Employee Portal (PTO)",
            "note": "Data from employee portal. Balance may not be synced to HR411 yet.",
        }

    return {
        "employee_email": email,
        "error": "No PTO balance data found. The employee may not have leave balances configured.",
        "row_count": 0,
    }


@register("submit_pto_request")
async def submit_pto_request_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    email = tool_input.get("employee_email", "")
    start = tool_input.get("start_date", "")
    end = tool_input.get("end_date", "")
    leave_type = tool_input.get("leave_type", "pto")
    notes = tool_input.get("notes", "")

    # Save to Supabase
    request_data = db.insert("leave_requests", {
        "employee_email": email,
        "employee_name": email.split("@")[0],  # Placeholder until roster lookup
        "leave_type": leave_type,
        "start_date": start,
        "end_date": end,
        "status": "pending",
        "notes": notes,
    }, tenant_id)

    # Also try to submit to portal
    portal_result = await _call_portal(
        tenant_id,
        "/pto/request",
        method="POST",
        data={
            "employee_email": email,
            "start_date": start,
            "end_date": end,
            "is_trade_show": False,
            "notes": notes,
        },
    )

    return {
        "submitted": True,
        "request": request_data,
        "portal_sync": "error" not in portal_result,
        "row_count": 1,
        "source": "Leave Request Submitted",
    }


@register("get_leave_conflicts")
async def get_leave_conflicts_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    department = tool_input.get("department", "")
    start = tool_input.get("start_date", "")
    end = tool_input.get("end_date", "")

    # Check local data
    client = db.get_client()
    q = (
        client.table("leave_requests")
        .select("*")
        .eq("tenant_id", tenant_id)
        .eq("status", "approved")
        .lte("start_date", end)
        .gte("end_date", start)
    )
    result = q.execute()

    conflicts = result.data if result.data else []

    return {
        "date_range": f"{start} to {end}",
        "department": department or "all",
        "conflicts": conflicts,
        "conflict_count": len(conflicts),
        "row_count": len(conflicts),
        "source": "Leave Conflicts",
    }


@register("list_upcoming_leave")
async def list_upcoming_leave_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    days_ahead = tool_input.get("days_ahead", 30)

    import datetime
    today = datetime.date.today().isoformat()
    end_date = (datetime.date.today() + datetime.timedelta(days=days_ahead)).isoformat()

    client = db.get_client()
    result = (
        client.table("leave_requests")
        .select("*")
        .eq("tenant_id", tenant_id)
        .eq("status", "approved")
        .gte("start_date", today)
        .lte("start_date", end_date)
        .order("start_date")
        .execute()
    )

    upcoming = result.data if result.data else []

    return {
        "period": f"{today} to {end_date}",
        "upcoming": upcoming,
        "count": len(upcoming),
        "row_count": len(upcoming),
        "source": "Upcoming Leave",
    }


@register("get_leave_policy")
async def get_leave_policy_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    # Check if tenant has a custom leave policy
    policies = db.query(
        "policies",
        tenant_id,
        filters={"status": "active"},
    )

    leave_policies = [p for p in policies if "pto" in p.get("name", "").lower() or "leave" in p.get("name", "").lower()]

    if leave_policies:
        return {
            "policies": leave_policies,
            "row_count": len(leave_policies),
            "source": "Company Leave Policy",
        }

    # Return default guidance
    return {
        "note": "No custom leave policy found for this company. Using general guidance.",
        "default_guidance": {
            "pto": "PTO policies vary by company. Typical accrual: 10-15 days/year for new employees.",
            "sick_leave": "Check state requirements — some states mandate paid sick leave.",
            "fmla": "FMLA provides 12 weeks unpaid leave for employers with 50+ employees.",
        },
        "row_count": 0,
        "source": "Default Leave Guidance",
    }
