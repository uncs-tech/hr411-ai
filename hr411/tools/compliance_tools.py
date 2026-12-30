"""Compliance tools for the agentic engine.

4 tools for federal and state employment law lookup.
"""
from __future__ import annotations

from hr411.tools.registry import register
from hr411.knowledge import federal_law, state_law

# ── Tool Definitions (Anthropic format) ─────────────────────────────

TOOLS = [
    {
        "name": "search_federal_law",
        "description": "Search federal employment law database by keyword and optional topic. Returns matching statutes with key provisions, applicability thresholds, and common violations. Topics: wage_hour, overtime, discrimination, leave, safety, benefits, immigration, harassment, accommodation, pregnancy, military.",
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search keyword (e.g., 'overtime', 'disability accommodation', 'family leave')",
                },
                "topic": {
                    "type": "string",
                    "description": "Optional topic filter (e.g., 'wage_hour', 'discrimination', 'leave', 'safety')",
                },
            },
            "required": ["query"],
        },
    },
    {
        "name": "search_state_law",
        "description": "Search state-specific employment law by state code and optional topic. Returns minimum wage, overtime rules, leave laws, anti-discrimination protections, posting requirements, and more. Currently covers: FL, CA, NY, TX.",
        "input_schema": {
            "type": "object",
            "properties": {
                "state": {
                    "type": "string",
                    "description": "Two-letter state code (e.g., 'FL', 'CA', 'NY', 'TX')",
                },
                "topic": {
                    "type": "string",
                    "description": "Optional specific topic (e.g., 'minimum_wage', 'paid_leave', 'harassment_training', 'anti_discrimination', 'workers_comp')",
                },
            },
            "required": ["state"],
        },
    },
    {
        "name": "get_compliance_checklist",
        "description": "Get a checklist of all federal employment laws that apply to an employer based on their employee count. Use this when a client asks 'what do I need to comply with?' or when their headcount changes.",
        "input_schema": {
            "type": "object",
            "properties": {
                "employee_count": {
                    "type": "integer",
                    "description": "Number of employees",
                },
                "state": {
                    "type": "string",
                    "description": "Two-letter state code for state-specific requirements",
                },
            },
            "required": ["employee_count"],
        },
    },
    {
        "name": "check_requirement",
        "description": "Check whether a specific requirement applies in a given state for a given employer size. Returns a yes/no answer with the relevant statute citation.",
        "input_schema": {
            "type": "object",
            "properties": {
                "requirement": {
                    "type": "string",
                    "description": "The requirement to check (e.g., 'paid sick leave', 'harassment training', 'FMLA', 'workers comp')",
                },
                "state": {
                    "type": "string",
                    "description": "Two-letter state code",
                },
                "employee_count": {
                    "type": "integer",
                    "description": "Number of employees",
                },
            },
            "required": ["requirement", "state"],
        },
    },
]


# ── Tool Handlers ───────────────────────────────────────────────────

@register("search_federal_law")
async def search_federal_law_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    query = tool_input.get("query", "")
    topic = tool_input.get("topic", "")
    results = federal_law.search(query, topic)
    return {
        "results": results,
        "row_count": len(results),
        "source": "Federal Employment Law Knowledge Base",
    }


@register("search_state_law")
async def search_state_law_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    state_code = tool_input.get("state", "")
    topic = tool_input.get("topic", "")
    result = state_law.search(state_code, topic)
    return {
        "result": result,
        "row_count": 1 if result and "error" not in result else 0,
        "source": f"State Employment Law: {state_code}",
    }


@register("get_compliance_checklist")
async def get_compliance_checklist_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    employee_count = tool_input.get("employee_count", 1)
    state_code = tool_input.get("state", "")

    # Federal laws that apply at this headcount
    applicable = federal_law.get_by_threshold(employee_count)

    checklist = []
    for law in applicable:
        checklist.append({
            "law": law["name"],
            "citation": law.get("citation", ""),
            "threshold": f"{law.get('employee_threshold', 1)}+ employees",
            "agency": law.get("agency", ""),
            "key_obligation": law.get("key_provisions", [""])[0] if law.get("key_provisions") else "",
        })

    # State-specific additions
    state_info = None
    if state_code:
        state_result = state_law.search(state_code)
        if state_result and "error" not in state_result:
            state_info = {
                "state": state_code,
                "minimum_wage": state_result.get("minimum_wage", "Federal minimum"),
                "workers_comp_required": state_result.get("workers_comp", {}).get("required", "Unknown"),
                "paid_sick_leave": state_result.get("paid_leave", {}).get("paid_sick_leave", "No state requirement"),
                "harassment_training": state_result.get("harassment_training", "Not required"),
                "posting_requirements": state_result.get("posting_requirements", []),
            }

    return {
        "employee_count": employee_count,
        "federal_laws_applicable": len(checklist),
        "checklist": checklist,
        "state_requirements": state_info,
        "row_count": len(checklist),
        "source": "Compliance Checklist",
    }


@register("check_requirement")
async def check_requirement_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    requirement = tool_input.get("requirement", "").lower()
    state_code = tool_input.get("state", "").upper()
    employee_count = tool_input.get("employee_count", 0)

    result = {"requirement": requirement, "state": state_code, "employee_count": employee_count}

    # Check state law
    state_result = state_law.search(state_code)
    if state_result and "error" not in state_result:
        # Map common requirement names to state law keys
        mapping = {
            "paid sick leave": "paid_leave",
            "sick leave": "paid_leave",
            "harassment training": "harassment_training",
            "pay transparency": "pay_transparency",
            "workers comp": "workers_comp",
            "workers compensation": "workers_comp",
            "ban the box": "ban_the_box",
            "drug testing": "drug_testing",
            "non compete": "non_compete",
            "meal breaks": "meal_breaks",
            "overtime": "overtime",
        }

        for key_phrase, state_key in mapping.items():
            if key_phrase in requirement:
                state_data = state_result.get(state_key)
                if state_data is not None:
                    result["state_requirement"] = state_data
                    result["applies"] = bool(state_data) and state_data not in (False, "No state requirement", "Not required by state law")
                    break

    # Check federal law
    if "fmla" in requirement:
        result["federal_requirement"] = "FMLA applies to employers with 50+ employees within 75 miles"
        result["federal_applies"] = employee_count >= 50
    elif "cobra" in requirement:
        result["federal_requirement"] = "COBRA applies to employers with 20+ employees"
        result["federal_applies"] = employee_count >= 20
    elif "ada" in requirement or "disability" in requirement:
        result["federal_requirement"] = "ADA applies to employers with 15+ employees"
        result["federal_applies"] = employee_count >= 15
    elif "title vii" in requirement or "discrimination" in requirement:
        result["federal_requirement"] = "Title VII applies to employers with 15+ employees"
        result["federal_applies"] = employee_count >= 15

    result["row_count"] = 1
    result["source"] = "Requirement Check"
    return result
