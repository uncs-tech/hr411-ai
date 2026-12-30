"""Common tools shared across all agents.

query_hr_data: Read-only SQL against Supabase HR tables.
get_table_schema: Schema introspection.
"""
from __future__ import annotations

from hr411.tools.registry import register
from hr411.db import supabase as db
from hr411.sql_guard import validate_sql_safety

TOOLS = [
    {
        "name": "query_hr_data",
        "description": "Execute a read-only SQL query against the HR database (PostgreSQL). Use for ad-hoc data lookups across employees, leave_requests, leave_balances, policies, and compliance_log tables. All queries are automatically scoped to the current tenant.",
        "input_schema": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "A single SELECT statement. LIMIT 100 max. Tables: employees, leave_requests, leave_balances, policies, compliance_log.",
                },
            },
            "required": ["sql"],
        },
    },
    {
        "name": "get_table_schema",
        "description": "Get the schema (columns, types) of an HR database table. Use this to understand table structure before writing a query.",
        "input_schema": {
            "type": "object",
            "properties": {
                "table_name": {
                    "type": "string",
                    "description": "Table name (e.g., 'employees', 'leave_requests', 'policies')",
                },
            },
            "required": ["table_name"],
        },
    },
]

# WHY: Only allow queries against these tables. Prevents access to
# sessions, tenant_members (which contains access levels), or tenants.
_ALLOWED_TABLES = {
    "employees", "leave_requests", "leave_balances",
    "policies", "policy_templates", "compliance_log",
}


@register("query_hr_data")
async def query_hr_data_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    sql = tool_input.get("sql", "")

    # Validate SQL safety
    error = validate_sql_safety(sql, db_type="postgres")
    if error:
        return {"error": error, "rows": [], "row_count": 0}

    # Check table access
    sql_lower = sql.lower()
    for table in ("sessions", "tenant_members", "tenants"):
        if table in sql_lower:
            return {"error": f"Access to '{table}' table is not allowed.", "rows": [], "row_count": 0}

    # Inject tenant_id filter
    # WHY: Defense in depth — even though RLS should handle this, we
    # also modify the query to include tenant_id in the WHERE clause.
    if "where" in sql_lower:
        sql = sql.rstrip().rstrip(";")
        sql += f" AND tenant_id = '{tenant_id}'"
    else:
        sql = sql.rstrip().rstrip(";")
        sql += f" WHERE tenant_id = '{tenant_id}'"

    # Add LIMIT if missing
    if "limit" not in sql_lower:
        sql += " LIMIT 100"

    try:
        client = db.get_client()
        result = client.rpc("exec_sql", {"query": sql}).execute()
        rows = result.data if result.data else []

        return {
            "rows": rows[:100],
            "row_count": len(rows),
            "sql": sql,
            "source": "HR Database",
        }
    except Exception as e:
        return {"error": f"Query failed: {e}", "rows": [], "row_count": 0}


@register("get_table_schema")
async def get_table_schema_handler(tool_input: dict, access_level: int, tenant_id: str) -> dict:
    table_name = tool_input.get("table_name", "")

    if table_name not in _ALLOWED_TABLES:
        return {
            "error": f"Table '{table_name}' not accessible. Available: {sorted(_ALLOWED_TABLES)}",
            "row_count": 0,
        }

    # WHY: Use information_schema to introspect table structure.
    schema_sql = f"""
        SELECT column_name, data_type, is_nullable, column_default
        FROM information_schema.columns
        WHERE table_name = '{table_name}'
        ORDER BY ordinal_position
    """

    try:
        client = db.get_client()
        result = client.rpc("exec_sql", {"query": schema_sql}).execute()
        columns = result.data if result.data else []

        return {
            "table": table_name,
            "columns": columns,
            "row_count": len(columns),
            "source": f"Schema: {table_name}",
        }
    except Exception as e:
        return {"error": f"Schema lookup failed: {e}", "row_count": 0}
