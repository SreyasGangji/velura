"""
user_service.py — Load and save career-ops profiles (cv_md, profile_json, proof_points).

In local dev (no Supabase configured), falls back to reading the static files in
backend/assets/. In production, reads from the user_profiles Supabase table.
"""
from __future__ import annotations
import json as _json
import os
from functools import lru_cache
from pathlib import Path

_ASSETS = Path(__file__).parent.parent / "assets"

# ── Local file fallback (single-user dev mode) ──────────────────────────────

@lru_cache(maxsize=1)
def _load_local_cv() -> str:
    p = _ASSETS / "cv.md"
    return p.read_text(encoding="utf-8") if p.exists() else ""


@lru_cache(maxsize=1)
def _load_local_profile() -> dict:
    p = _ASSETS / "profile.json"
    if p.exists():
        return _json.loads(p.read_text(encoding="utf-8"))
    return {}


@lru_cache(maxsize=1)
def _load_local_proof_points() -> dict:
    p = _ASSETS / "proof_points.json"
    if p.exists():
        return _json.loads(p.read_text(encoding="utf-8"))
    return {"metrics": [], "technologies_used": [], "companies": [], "roles": []}


# ── Supabase client (lazy init) ──────────────────────────────────────────────

def _get_supabase():
    url = os.getenv("SUPABASE_URL") or os.getenv("NEXT_PUBLIC_SUPABASE_URL")
    key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    if not url or not key:
        return None
    try:
        from supabase import create_client
        return create_client(url, key)
    except Exception:
        return None


# ── Public API ────────────────────────────────────────────────────────────────

def get_user_profile(user_id: str | None) -> dict:
    """
    Return {cv_md, profile_json, proof_points} for the given user_id.
    Falls back to local asset files when Supabase is unavailable or user_id is None.
    """
    if user_id:
        sb = _get_supabase()
        if sb:
            try:
                row = sb.table("user_profiles").select("*").eq("user_id", user_id).single().execute()
                if row.data:
                    return {
                        "cv_md":         row.data.get("cv_md") or _load_local_cv(),
                        "profile_json":  row.data.get("profile_json") or _load_local_profile(),
                        "proof_points":  row.data.get("proof_points") or _load_local_proof_points(),
                    }
            except Exception as e:
                print(f"user_service: Supabase lookup failed ({e}), using local files")

    return {
        "cv_md":        _load_local_cv(),
        "profile_json": _load_local_profile(),
        "proof_points": _load_local_proof_points(),
    }


def save_user_profile(user_id: str, cv_md: str, profile_json: dict, proof_points: dict) -> bool:
    """Upsert career-ops profile in Supabase. Returns True on success."""
    sb = _get_supabase()
    if not sb:
        return False
    try:
        sb.table("user_profiles").upsert({
            "user_id":      user_id,
            "cv_md":        cv_md,
            "profile_json": profile_json,
            "proof_points": proof_points,
        }).execute()
        return True
    except Exception as e:
        print(f"user_service: save failed ({e})")
        return False


def has_profile(user_id: str) -> bool:
    """Return True if the user has a cv_md set (onboarding complete)."""
    sb = _get_supabase()
    if not sb:
        return bool(_load_local_cv())
    try:
        row = sb.table("user_profiles").select("cv_md").eq("user_id", user_id).single().execute()
        return bool(row.data and row.data.get("cv_md"))
    except Exception:
        return False
