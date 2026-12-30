"""Authentication and session management for hr411.ai.

Supports Microsoft Entra ID (Azure AD) and Google Workspace OIDC.
Sessions stored in Supabase (not in-memory like uncs.ai) for horizontal scaling.

RBAC Levels:
  L1 = Employee (ask questions, view own leave)
  L2 = Manager (view team data, approve leave)
  L3 = HR Admin (full access to all HR tools for their tenant)
  L4 = Platform Admin (cross-tenant, Jerry only)
"""
from __future__ import annotations

import hashlib
import logging
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import httpx
import jwt

from hr411 import config
from hr411.db import supabase as db

logger = logging.getLogger(__name__)

# ── JWKS Caching ────────────────────────────────────────────────────
# WHY: JWKS endpoints are rate-limited and add latency. Cache keys for 12 hours.
_jwks_cache: dict[str, tuple[dict, float]] = {}
_JWKS_CACHE_TTL = 43200  # 12 hours


async def _fetch_jwks(url: str) -> dict:
    """Fetch JWKS from an identity provider, with 12-hour cache."""
    if url in _jwks_cache:
        cached, cached_at = _jwks_cache[url]
        if time.time() - cached_at < _JWKS_CACHE_TTL:
            return cached

    async with httpx.AsyncClient() as client:
        resp = await client.get(url, timeout=10)
        resp.raise_for_status()
        jwks = resp.json()

    _jwks_cache[url] = (jwks, time.time())
    return jwks


def _get_signing_key(jwks: dict, kid: str) -> Optional[str]:
    """Find the RSA public key matching the token's kid."""
    for key in jwks.get("keys", []):
        if key.get("kid") == kid:
            from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicNumbers
            from cryptography.hazmat.primitives.asymmetric.padding import PKCS1v15
            from cryptography.hazmat.backends import default_backend
            import base64

            def _b64_to_int(b64: str) -> int:
                val = base64.urlsafe_b64decode(b64 + "==")
                return int.from_bytes(val, "big")

            n = _b64_to_int(key["n"])
            e = _b64_to_int(key["e"])
            pub_key = RSAPublicNumbers(e, n).public_key(default_backend())
            return pub_key
    return None


# ── Microsoft Entra ID (Azure AD) ──────────────────────────────────

MICROSOFT_JWKS_URL = "https://login.microsoftonline.com/common/discovery/v2.0/keys"


async def validate_microsoft_token(id_token: str) -> Optional[dict]:
    """Validate a Microsoft ID token and return claims.

    Returns dict with 'email', 'name' on success, None on failure.
    """
    try:
        # Decode header to get kid (key ID)
        header = jwt.get_unverified_header(id_token)
        kid = header.get("kid")
        if not kid:
            logger.warning("Microsoft token missing kid")
            return None

        # Fetch JWKS and find matching key
        jwks = await _fetch_jwks(MICROSOFT_JWKS_URL)
        pub_key = _get_signing_key(jwks, kid)
        if not pub_key:
            logger.warning("No matching key for kid=%s", kid)
            return None

        # Validate token
        claims = jwt.decode(
            id_token,
            pub_key,
            algorithms=["RS256"],
            audience=config.AZURE_CLIENT_ID,
            options={"verify_exp": True, "verify_aud": True},
        )

        email = (
            claims.get("preferred_username")
            or claims.get("email")
            or claims.get("upn", "")
        ).lower()

        name = claims.get("name", email.split("@")[0])

        if not email:
            logger.warning("Microsoft token has no email claim")
            return None

        return {"email": email, "name": name}

    except jwt.ExpiredSignatureError:
        logger.warning("Microsoft token expired")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning("Microsoft token invalid: %s", e)
        return None
    except Exception as e:
        logger.error("Microsoft token validation error: %s", e)
        return None


# ── Google Workspace OIDC ──────────────────────────────────────────

GOOGLE_JWKS_URL = "https://www.googleapis.com/oauth2/v3/certs"


async def validate_google_token(id_token: str) -> Optional[dict]:
    """Validate a Google ID token and return claims.

    Returns dict with 'email', 'name' on success, None on failure.
    """
    try:
        header = jwt.get_unverified_header(id_token)
        kid = header.get("kid")
        if not kid:
            logger.warning("Google token missing kid")
            return None

        jwks = await _fetch_jwks(GOOGLE_JWKS_URL)
        pub_key = _get_signing_key(jwks, kid)
        if not pub_key:
            logger.warning("No matching key for kid=%s", kid)
            return None

        claims = jwt.decode(
            id_token,
            pub_key,
            algorithms=["RS256"],
            audience=config.GOOGLE_CLIENT_ID,
            options={"verify_exp": True, "verify_aud": True},
        )

        email = claims.get("email", "").lower()
        name = claims.get("name", email.split("@")[0])

        if not email:
            logger.warning("Google token has no email claim")
            return None

        if not claims.get("email_verified", False):
            logger.warning("Google email not verified: %s", email)
            return None

        return {"email": email, "name": name}

    except jwt.ExpiredSignatureError:
        logger.warning("Google token expired")
        return None
    except jwt.InvalidTokenError as e:
        logger.warning("Google token invalid: %s", e)
        return None
    except Exception as e:
        logger.error("Google token validation error: %s", e)
        return None


# ── Session Management ─────────────────────────────────────────────

def _generate_token() -> str:
    """Generate a cryptographically secure session token."""
    return secrets.token_urlsafe(48)


async def create_session(
    email: str,
    name: str,
    tenant_id: str,
    role: str,
    access_level: int,
) -> str:
    """Create a session in Supabase and return the token."""
    token = _generate_token()
    expires_at = datetime.now(timezone.utc) + timedelta(
        hours=config.SESSION_MAX_AGE_HOURS
    )

    client = db.get_client()
    client.table("sessions").insert({
        "token": token,
        "tenant_id": tenant_id,
        "user_email": email,
        "user_name": name,
        "role": role,
        "access_level": access_level,
        "expires_at": expires_at.isoformat(),
    }).execute()

    logger.info("Session created for %s (tenant=%s, role=%s)", email, tenant_id, role)
    return token


async def validate_session(token: str) -> Optional[dict]:
    """Validate a session token. Returns session dict or None."""
    if not token:
        return None

    client = db.get_client()
    result = (
        client.table("sessions")
        .select("*")
        .eq("token", token)
        .execute()
    )

    if not result.data:
        return None

    session = result.data[0]

    # Check expiration
    expires_at = datetime.fromisoformat(session["expires_at"])
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) > expires_at:
        # Clean up expired session
        client.table("sessions").delete().eq("token", token).execute()
        return None

    return session


async def invalidate_session(token: str) -> None:
    """Delete a session."""
    client = db.get_client()
    client.table("sessions").delete().eq("token", token).execute()


async def cleanup_expired_sessions() -> int:
    """Remove all expired sessions. Returns count removed."""
    client = db.get_client()
    now = datetime.now(timezone.utc).isoformat()
    result = (
        client.table("sessions")
        .delete()
        .lt("expires_at", now)
        .execute()
    )
    count = len(result.data) if result.data else 0
    if count:
        logger.info("Cleaned up %d expired sessions", count)
    return count


# ── Tenant Resolution ──────────────────────────────────────────────

async def resolve_tenant_and_role(email: str) -> Optional[dict]:
    """Look up a user's tenant membership and role.

    Returns dict with tenant_id, tenant_name, role, access_level, or None.
    """
    client = db.get_client()

    # Find active membership for this email
    result = (
        client.table("tenant_members")
        .select("tenant_id, role, access_level, tenants(id, name, domain, state, portal_url)")
        .eq("email", email)
        .eq("is_active", True)
        .limit(1)
        .execute()
    )

    if not result.data:
        return None

    member = result.data[0]
    tenant = member.get("tenants", {})

    return {
        "tenant_id": member["tenant_id"],
        "tenant_name": tenant.get("name", ""),
        "tenant_domain": tenant.get("domain", ""),
        "tenant_state": tenant.get("state", "FL"),
        "portal_url": tenant.get("portal_url", ""),
        "role": member["role"],
        "access_level": member["access_level"],
    }


# ── Request Helper ─────────────────────────────────────────────────

def extract_token(request) -> Optional[str]:
    """Extract session token from Authorization header or cookie."""
    auth = request.headers.get("authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]

    return request.cookies.get("hr411_session")
