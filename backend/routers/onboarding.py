"""
/api/onboarding — Profile setup endpoints for new users.
"""
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel
from typing import Optional

from services.auth_service import extract_user_id
from services.user_service import save_user_profile, has_profile

router = APIRouter()


class SaveProfileRequest(BaseModel):
    cv_md: str
    profile_json: dict
    proof_points: dict


class ExtractCvRequest(BaseModel):
    file_id: str


@router.post("/save-profile")
async def save_profile(
    req: SaveProfileRequest,
    authorization: Optional[str] = Header(None),
):
    user_id = extract_user_id(authorization)
    if not user_id:
        raise HTTPException(401, "Authentication required")
    cv_md = req.cv_md.strip()
    if not cv_md:
        # User skipped the upload step — use the existing local cv.md as fallback
        from services.user_service import _load_local_cv
        cv_md = _load_local_cv()
        if not cv_md:
            raise HTTPException(400, "No resume found. Please upload your resume first.")
    req = req.model_copy(update={"cv_md": cv_md})
    if len(req.cv_md) > 50_000:
        raise HTTPException(400, "cv_md too long (max 50,000 chars)")
    ok = save_user_profile(user_id, req.cv_md, req.profile_json, req.proof_points)
    if not ok:
        # Supabase unavailable — store locally for single-user dev
        import json, os
        from pathlib import Path
        assets = Path("./assets")
        (assets / "cv.md").write_text(req.cv_md, encoding="utf-8")
        (assets / "profile.json").write_text(json.dumps(req.profile_json, indent=2), encoding="utf-8")
        (assets / "proof_points.json").write_text(json.dumps(req.proof_points, indent=2), encoding="utf-8")
        # Clear lru_cache so new files are picked up
        from services.user_service import _load_local_cv, _load_local_profile, _load_local_proof_points
        _load_local_cv.cache_clear()
        _load_local_profile.cache_clear()
        _load_local_proof_points.cache_clear()
    return {"ok": True}


@router.get("/has-profile")
async def check_has_profile(
    authorization: Optional[str] = Header(None),
):
    user_id = extract_user_id(authorization)
    if not user_id:
        return {"has_profile": False}
    return {"has_profile": has_profile(user_id)}


@router.post("/extract-cv")
async def extract_cv(req: ExtractCvRequest):
    """
    Return cv_md from the currently uploaded base_resume.tex.
    Called after upload to show a preview in the onboarding wizard.
    """
    from pathlib import Path
    from services.resume_parser import parse_resume
    from services.user_service import _load_local_cv

    try:
        resume_path = Path("./assets/base_resume.tex")
        if resume_path.exists():
            tex = resume_path.read_text(encoding="utf-8")
            parsed = parse_resume(tex)
            # Build a simple markdown version from parsed data
            lines = []
            if parsed.get("summary"):
                lines.append(f"## Summary\n{parsed['summary']}\n")
            for exp in parsed.get("experience", []):
                lines.append(f"### {exp['company']} — {exp['title']}")
                for b in exp.get("bullets", []):
                    lines.append(f"- {b}")
                lines.append("")
            cv_md = "\n".join(lines)
            return {"cv_md": cv_md}
    except Exception as e:
        print(f"extract-cv error: {e}")

    # Fallback: return the current local cv.md
    return {"cv_md": _load_local_cv()}
