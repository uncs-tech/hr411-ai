"""AWS Secrets Manager integration with .env fallback.

WHY: Production reads from AWS (encrypted, audited, rotatable) while
local dev works with .env files. Same pattern proven on uncs.ai.
"""
from __future__ import annotations

import logging
import os
import time

logger = logging.getLogger(__name__)

# WHY: Cache secrets in memory for 5 minutes. Secrets Manager charges per
# API call ($0.05/10K calls) and adds ~50ms latency.
_cache: dict[str, tuple[str, float]] = {}
_CACHE_TTL = 300  # 5 minutes

_boto_client = None
_boto_available = None


def _get_boto_client():
    """Lazy-init the Secrets Manager client. Returns None if boto3 unavailable."""
    global _boto_client, _boto_available

    if _boto_available is False:
        return None

    if _boto_client is not None:
        return _boto_client

    try:
        import boto3
        _boto_client = boto3.client("secretsmanager", region_name="us-east-2")
        _boto_available = True
        logger.info("AWS Secrets Manager client initialized (us-east-2)")
        return _boto_client
    except Exception as e:
        _boto_available = False
        logger.info("AWS Secrets Manager not available (using .env fallback): %s", e)
        return None


def get_secret(name: str, default: str = "") -> str:
    """Get a secret value. AWS Secrets Manager first, .env fallback."""
    # Check memory cache first
    if name in _cache:
        value, cached_at = _cache[name]
        if time.time() - cached_at < _CACHE_TTL:
            return value

    # Try AWS Secrets Manager
    client = _get_boto_client()
    if client is not None:
        try:
            import json
            response = client.get_secret_value(SecretId="hr411-ai/config")
            secrets = json.loads(response["SecretString"])
            if name in secrets:
                value = secrets[name]
                _cache[name] = (value, time.time())
                return value
        except Exception as e:
            logger.debug("Secrets Manager lookup failed for %s: %s", name, e)

    # Fall back to environment variable (.env loaded by python-dotenv)
    value = os.getenv(name, default)
    if value:
        _cache[name] = (value, time.time())
    return value


def clear_cache():
    """Clear the secrets cache. Useful after rotation."""
    _cache.clear()
