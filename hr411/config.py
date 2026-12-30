"""Configuration for hr411.ai platform."""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent.parent

from hr411.secrets import get_secret

# ── Claude API ──────────────────────────────────────────────────────
ANTHROPIC_API_KEY = get_secret("ANTHROPIC_API_KEY")
# WHY: Sonnet 4.6 balances cost and quality for HR queries. Opus is overkill
# for compliance lookups; Haiku is used only for intent classification.
MODEL = "claude-sonnet-4-6"
MODEL_FAST = "claude-haiku-4-5-20251001"  # WHY: Intent classification only — cheap + fast
MAX_ITERATIONS = 15  # WHY: HR queries rarely need >10 tool calls; 15 is a safe ceiling
ANSWER_MAX_TOKENS = 8192

# ── Supabase ────────────────────────────────────────────────────────
SUPABASE_URL = get_secret("SUPABASE_URL")
SUPABASE_SERVICE_KEY = get_secret("SUPABASE_SERVICE_KEY")
SUPABASE_ANON_KEY = get_secret("SUPABASE_ANON_KEY")

# ── Microsoft Entra ID (Azure AD) SSO ───────────────────────────────
AZURE_CLIENT_ID = get_secret("AZURE_CLIENT_ID")
AZURE_TENANT_ID = get_secret("AZURE_TENANT_ID")

# ── Google Workspace OIDC ───────────────────────────────────────────
GOOGLE_CLIENT_ID = get_secret("GOOGLE_CLIENT_ID")

# ── Session ─────────────────────────────────────────────────────────
# WHY: Used for signing session tokens. Must be unique per deployment.
HR411_SECRET_KEY = get_secret("HR411_SECRET_KEY", "dev-secret-change-me")
SESSION_MAX_AGE_HOURS = 8  # WHY: 8-hour workday session, same as uncs.ai

# ── Sentry ──────────────────────────────────────────────────────────
SENTRY_DSN = get_secret("SENTRY_DSN")

# ── Feature Flags ───────────────────────────────────────────────────
# WHY: Always true for hr411 — no legacy pipeline to gate against.
AGENTIC_LOOP_ENABLED = True


def is_sso_configured() -> bool:
    return bool(AZURE_CLIENT_ID) and bool(AZURE_TENANT_ID)


def is_google_configured() -> bool:
    return bool(GOOGLE_CLIENT_ID)
