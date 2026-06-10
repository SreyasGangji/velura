"""
/api/generate — Full tailoring pipeline
1. Validate auth + rate limit
2. Load base resume + cover letter tex
3. AI tailors resume (career-ops evaluation + rewrite)
4. AI fills cover letter (with personalization hooks)
5. Compile both to PDF (parallel)
6. Validate resume = 1 page (retry if not)
7. Score ATS + Job Fit
8. Save everything, return job_id
"""
from fastapi import APIRouter, HTTPException, Header
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator
from typing import Optional
import asyncio
import uuid
import os
import re
import traceback
from collections import defaultdict
from datetime import datetime, timezone

from services.ai_service import tailor_resume, generate_cover_letter, score_ats, job_fit_score
from services.latex_service import compile_tex, validate_single_page, extract_text, extract_text_from_latex
from services.user_service import get_user_profile
from services.auth_service import extract_user_id

router = APIRouter()

BASE_RESUME_PATH = os.getenv("BASE_RESUME_PATH", "./assets/base_resume.tex")
BASE_CL_PATH     = os.getenv("BASE_CL_PATH",     "./assets/base_coverletter.tex")

# In-memory job store (replaced by Supabase in Phase 5+ full deployment)
job_store: dict = {}

# Rate limiting: track per-user request timestamps
_rate_limit: dict[str, list[datetime]] = defaultdict(list)
_RATE_LIMIT_MAX  = 10
_RATE_LIMIT_SECS = 3600

# Input size limits
_MAX_JD_CHARS = 10_000
_MAX_TEX_CHARS = 50_000


def _check_rate_limit(user_id: str) -> None:
    now = datetime.now(timezone.utc)
    window_start = now.timestamp() - _RATE_LIMIT_SECS
    recent = [t for t in _rate_limit[user_id] if t.timestamp() > window_start]
    _rate_limit[user_id] = recent
    if len(recent) >= _RATE_LIMIT_MAX:
        raise HTTPException(429, f"Rate limit exceeded: max {_RATE_LIMIT_MAX} generates per hour")
    _rate_limit[user_id].append(now)


def _sanitize_text_input(text: str, max_chars: int, field_name: str) -> str:
    """Strip null bytes and enforce max length."""
    text = text.replace("\x00", "")
    if len(text) > max_chars:
        raise HTTPException(400, f"{field_name} exceeds maximum length of {max_chars} characters")
    return text


class GenerateRequest(BaseModel):
    jd: str
    company: str
    job_title: str
    keywords: dict

    @field_validator("jd")
    @classmethod
    def validate_jd(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Job description cannot be empty")
        if len(v) > _MAX_JD_CHARS:
            raise ValueError(f"Job description too long (max {_MAX_JD_CHARS} chars)")
        return v.replace("\x00", "")

    @field_validator("company", "job_title")
    @classmethod
    def validate_short_text(cls, v: str) -> str:
        v = v.strip().replace("\x00", "")
        if not v:
            raise ValueError("Field cannot be empty")
        if len(v) > 200:
            raise ValueError("Field too long (max 200 chars)")
        return v


@router.post("")
async def generate(
    req: GenerateRequest,
    authorization: Optional[str] = Header(None),
):
    try:
        user_id = extract_user_id(authorization)
        if user_id:
            _check_rate_limit(user_id)
        return await asyncio.wait_for(_generate_inner(req, user_id), timeout=120)
    except asyncio.TimeoutError:
        raise HTTPException(504, "Generation timed out after 120 seconds — please try again")
    except HTTPException:
        raise
    except Exception:
        traceback.print_exc()
        return JSONResponse(status_code=500, content={"detail": traceback.format_exc()})


async def _generate_inner(req: GenerateRequest, user_id: str | None):
    # Load base files
    try:
        resume_tex = open(BASE_RESUME_PATH, encoding="utf-8").read()
        cl_tex     = open(BASE_CL_PATH, encoding="utf-8").read()
    except FileNotFoundError:
        raise HTTPException(500, "Base resume or cover letter not found. Please upload via Resume Library.")

    if len(resume_tex) > _MAX_TEX_CHARS or len(cl_tex) > _MAX_TEX_CHARS:
        raise HTTPException(400, "Resume or cover letter file exceeds maximum size")

    original_data = _extract_original_data(resume_tex)

    # Load career-ops profile
    user_profile = get_user_profile(user_id)

    # Step 1: Tailor resume
    tailored_resume, tailored_json = tailor_resume(
        resume_tex=resume_tex,
        jd=req.jd,
        job_title=req.job_title,
        company=req.company,
        keywords=req.keywords,
        original_data=original_data,
        cv_md=user_profile.get("cv_md", ""),
        profile_json=user_profile.get("profile_json"),
    )

    # Step 2: Fill cover letter (non-fatal)
    cl_warning = None
    try:
        filled_cl, cl_ai_ok = generate_cover_letter(
            cl_tex=cl_tex,
            resume_tex=tailored_resume,
            jd=req.jd,
            job_title=req.job_title,
            company=req.company,
            keywords=req.keywords,
            evaluation=tailored_json.get("evaluation"),
            profile_json=user_profile.get("profile_json"),
        )
        if not cl_ai_ok:
            cl_warning = "Cover letter used the base template due to a formatting issue — edit it in the review screen."
    except Exception as e:
        print(f"CL generation error (non-fatal): {e}")
        filled_cl = cl_tex
        cl_warning = "Cover letter generation failed — using base template."

    # Step 3 + 5: Compile resume and cover letter in parallel
    try:
        resume_pdf_task = asyncio.get_event_loop().run_in_executor(None, compile_tex, tailored_resume, "resume")
        cl_pdf_task     = asyncio.get_event_loop().run_in_executor(None, _safe_compile_cl, filled_cl)
        resume_pdf, cl_pdf_result = await asyncio.gather(resume_pdf_task, cl_pdf_task)
        cl_pdf, cl_compile_err = cl_pdf_result
        if cl_compile_err:
            cl_warning = f"Resume generated. CL had a formatting issue — edit it in the review screen."
    except Exception as e:
        raise HTTPException(500, detail=f"Resume compilation failed: {e}")

    # Step 4: Validate single page — retry with tighter spacing if not
    is_single, pages = validate_single_page(resume_pdf)
    if not is_single:
        tailored_resume = _tighten_resume(tailored_resume, pages)
        try:
            resume_pdf = compile_tex(tailored_resume, "resume")
        except Exception as e:
            raise HTTPException(500, detail=f"Resume recompile failed: {e}")

    # Step 6: ATS score
    resume_text = extract_text(resume_pdf)
    if not resume_text.strip():
        resume_text = extract_text_from_latex(tailored_resume)
    ats = score_ats(resume_text, req.keywords, req.job_title, req.jd)

    # Step 7: Job Fit score
    fit = job_fit_score(
        resume_tex=tailored_resume,
        jd=req.jd,
        job_title=req.job_title,
        keywords=req.keywords,
        archetype=tailored_json.get("archetype", "General SWE"),
    )

    # Step 8: Save job
    job_id = str(uuid.uuid4())
    evaluation = tailored_json.get("evaluation") or {}

    job_store[job_id] = {
        "job_id":                job_id,
        "user_id":               user_id,
        "company":               req.company,
        "job_title":             req.job_title,
        "date":                  _now_iso(),
        "ats_score":             ats["overall"],
        "resume_tex":            tailored_resume,
        "coverletter_tex":       filled_cl,
        "resume_pdf":            resume_pdf,
        "coverletter_pdf":       cl_pdf,
        "ats":                   ats,
        "keywords_required":     req.keywords.get("required", []),
        "keywords_nice_to_have": req.keywords.get("nice_to_have", []),
        "status":                "tailored",
        "cl_warning":            cl_warning,
        "tailored_json":         tailored_json,
        "job_fit":               fit,
        "evaluation":            evaluation,
    }

    # Keep only last 10 per user in memory (Supabase stores all permanently)
    user_jobs = [k for k, v in job_store.items() if v.get("user_id") == user_id]
    if len(user_jobs) > 10:
        oldest = sorted(user_jobs, key=lambda k: job_store[k]["date"])[0]
        del job_store[oldest]

    return {
        "job_id":        job_id,
        "ats_score":     ats["overall"],
        "cl_warning":    cl_warning,
        "archetype":     tailored_json.get("archetype"),
        "tailored_json": tailored_json,
        "job_fit":       fit,
        "evaluation":    evaluation,
    }


def _safe_compile_cl(cl_tex: str) -> tuple[bytes | None, str | None]:
    """Compile cover letter — returns (pdf, error_msg). Never raises."""
    try:
        return compile_tex(cl_tex, "coverletter"), None
    except Exception as e:
        return None, str(e)


def _extract_original_data(tex: str) -> dict:
    """Extract companies, dates, skills from original tex for hallucination validation."""
    exp_m = re.search(r'\\section\{?EXPERIENCE\}?(.*?)(?=\\section|\Z)', tex, re.DOTALL | re.IGNORECASE)
    exp_block = exp_m.group(1) if exp_m else tex
    companies_new = re.findall(r'\}\}\n\s+\\textbf\{([^}]+)\}', exp_block)
    companies_old = re.findall(r'\\textbf\{[^}]+\}\s*\\hfill\s*\\textit\{([^}]+)\}\s*\\hfill', tex)
    companies = list(set(companies_new + companies_old))

    dates = list(set(re.findall(
        r'(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{4}', tex
    )))

    skills_block = re.search(
        r'\\section\*?\{(?:TECHNICAL\s+SKILLS|Technical\s+Skills)\}(.*?)(?=\\section|\Z)',
        tex, re.DOTALL | re.IGNORECASE,
    )
    skills_text = skills_block.group(1) if skills_block else ""
    skills = list(set(re.findall(
        r'\b[A-Z][a-zA-Z0-9+#./]+(?:\s+[A-Z][a-zA-Z0-9+#./]+)?\b', skills_text
    )))[:30]

    return {"companies": companies, "dates": dates, "skills": skills}


def _tighten_resume(tex: str, pages: int) -> str:
    """Reduce spacing to force single page."""
    def reduce_vspace(m: re.Match) -> str:
        val = float(m.group(1))
        return f"\\vspace{{{val * 0.8:.2f}{m.group(2)}}}"
    tightened = re.sub(r'\\vspace\{(\d+\.?\d*)(cm|in|pt)\}', reduce_vspace, tex)
    tightened = tightened.replace("top=0.35in", "top=0.10in")
    tightened = tightened.replace("bottom=0.35in", "bottom=0.10in")
    return tightened


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
