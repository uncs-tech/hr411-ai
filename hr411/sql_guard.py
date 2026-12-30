"""Shared SQL validation for all database backends.

WHY: Single source of truth for SQL safety checks. Prevents write operations,
multi-statement injection, and unauthorized PRAGMA access. Proven on uncs.ai
across SQLite, MySQL, and PostgreSQL backends.

Used by: tools, Supabase queries.
"""
from __future__ import annotations

import re

# WHY: Token-level check catches write keywords even in subqueries or CTEs.
_UNSAFE_TOKENS = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "REPLACE",
    "TRUNCATE", "ATTACH", "DETACH", "VACUUM", "REINDEX",
}

# WHY: Allowed first keywords by database type.
_ALLOWED_FIRST_KEYWORDS = {
    "sqlite": {"SELECT", "WITH", "PRAGMA"},
    "mysql": {"SELECT", "WITH", "SHOW", "DESCRIBE", "DESC", "EXPLAIN"},
    "postgres": {"SELECT", "WITH", "SHOW", "EXPLAIN"},
}


def strip_sql_comments(sql: str) -> str:
    """Remove SQL comments (-- and /* */) from a query.

    WHY: The LLM often prepends '-- description' comments which are harmless
    but trip the first-keyword check.
    """
    result = re.sub(r'--[^\n]*\n?', '', sql).strip()
    result = re.sub(r'/\*.*?\*/', '', result, flags=re.DOTALL).strip()
    return result


def validate_sql_safety(sql: str, db_type: str = "postgres") -> str | None:
    """Check a SQL query for safety. Returns error string or None if safe.

    This is the ONLY function that decides whether a SQL query executes.
    """
    if not sql or not sql.strip():
        return "Empty SQL query"

    sql = sql.strip().rstrip(";")

    # WHY: Reject multiple statements — remaining ; after strip is suspicious.
    if ";" in sql:
        return "Multiple SQL statements not allowed. Send one SELECT at a time."

    # WHY: Check the first keyword to determine statement type.
    sql_clean = strip_sql_comments(sql)
    first_word = sql_clean.split()[0].upper() if sql_clean else ""

    allowed = _ALLOWED_FIRST_KEYWORDS.get(db_type, _ALLOWED_FIRST_KEYWORDS["postgres"])
    if first_word not in allowed:
        return f"Only {'/'.join(sorted(allowed))} queries are allowed. Got: {first_word}"

    # WHY: Token-level defense in depth — catches write keywords in subqueries.
    sql_no_strings = _strip_string_literals(sql)
    tokens = set(re.findall(r"[A-Z_]+", sql_no_strings.upper()))

    for unsafe in _UNSAFE_TOKENS:
        if unsafe in tokens:
            return f"Write operation '{unsafe}' is not allowed. Read-only queries only."

    return None


def _strip_string_literals(sql: str) -> str:
    """Remove string literals from SQL to avoid false positives.

    WHY: A query like WHERE subject LIKE '%update%' contains 'update' inside
    a string literal. Strip literals before tokenizing so we only check structure.
    """
    result = re.sub(r"'(?:[^']*(?:'')?)*'", "''", sql)
    result = re.sub(r'"(?:[^"]*(?:"")?)*"', '""', result)
    return result
