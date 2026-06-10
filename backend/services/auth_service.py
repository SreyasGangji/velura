"""
auth_service.py — JWT validation and user extraction from Supabase tokens.

In local dev mode (no Supabase configured), returns a fixed dev user_id
so single-user local testing works without auth.
"""
from __future__ import annotations
import os
import jwt as _pyjwt
from functools import lru_cache

_SUPABASE_JWT_SECRET = os.getenv("SUPABASE_JWT_SECRET", "")
_DEV_USER_ID = "local-dev-user"
_DEV_MODE = not bool(_SUPABASE_JWT_SECRET)

if _DEV_MODE:
    print("WARNING: SUPABASE_JWT_SECRET not set — running in dev mode (no auth enforcement)")


def extract_user_id(authorization: str | None) -> str | None:
    """
    Extract Supabase user_id from a Bearer JWT token.
    Returns None if token is invalid or absent.
    In dev mode (no JWT secret), returns the dev user_id placeholder.
    """
    if _DEV_MODE:
        return _DEV_USER_ID

    if not authorization or not authorization.startswith("Bearer "):
        return None

    token = authorization[len("Bearer "):]
    try:
        payload = _pyjwt.decode(
            token,
            _SUPABASE_JWT_SECRET,
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
        return payload.get("sub")
    except _pyjwt.ExpiredSignatureError:
        return None
    except _pyjwt.InvalidTokenError:
        return None


def require_user_id(authorization: str | None) -> str:
    """
    Like extract_user_id but raises ValueError if auth fails (non-dev mode).
    In dev mode always succeeds.
    """
    uid = extract_user_id(authorization)
    if uid is None:
        raise ValueError("Unauthorized: valid Supabase Bearer token required")
    return uid
