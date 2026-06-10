from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List
from services.latex_service import compile_tex, validate_single_page
from routers.generate import job_store

router = APIRouter()


class RecompileRequest(BaseModel):
    job_id: str
    resume_tex: str
    coverletter_tex: str


class KeywordsRecompileRequest(BaseModel):
    job_id: str
    keywords_to_add: List[str]


@router.post("")
async def recompile(req: RecompileRequest):
    job = job_store.get(req.job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    try:
        resume_pdf = compile_tex(req.resume_tex, "resume")
    except RuntimeError as e:
        raise HTTPException(400, f"Resume compile error: {e}")

    is_single, pages = validate_single_page(resume_pdf)

    try:
        cl_pdf = compile_tex(req.coverletter_tex, "coverletter")
    except RuntimeError as e:
        raise HTTPException(400, f"Cover letter compile error: {e}")

    job_store[req.job_id].update({
        "resume_tex":      req.resume_tex,
        "coverletter_tex": req.coverletter_tex,
        "resume_pdf":      resume_pdf,
        "coverletter_pdf": cl_pdf,
    })

    return {
        "success":    True,
        "single_page": is_single,
        "pages":      pages,
    }


@router.post("/keywords")
async def recompile_keywords(req: KeywordsRecompileRequest):
    """Incorporate missing keywords into the current tailored resume via AI."""
    job = job_store.get(req.job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if not req.keywords_to_add:
        raise HTTPException(400, "No keywords provided")

    try:
        from services.ai_service import incorporate_keywords
        from services.resume_parser import parse_resume, inject_tailored_json

        parsed = parse_resume(job["resume_tex"])
        updated_exp = incorporate_keywords(parsed["experience"], req.keywords_to_add)

        updated_tailored = {
            "summary": parsed["summary"],
            "experience": updated_exp,
        }
        new_tex = inject_tailored_json(job["resume_tex"], updated_tailored)
        resume_pdf = compile_tex(new_tex, "resume")
    except Exception as e:
        raise HTTPException(500, f"Keyword incorporation failed: {e}")

    is_single, pages = validate_single_page(resume_pdf)

    job_store[req.job_id].update({
        "resume_tex": new_tex,
        "resume_pdf": resume_pdf,
    })

    # Return parsed structured content so the frontend can sync its editor state
    parsed_new = parse_resume(new_tex)
    structured = {
        "summary": parsed_new.get("summary", ""),
        "experience": [
            {"company": e["company"], "title": e["title"], "bullets": e["bullets"]}
            for e in parsed_new.get("experience", [])
        ],
    }

    return {
        "success":    True,
        "single_page": is_single,
        "pages":       pages,
        "resume_tex":  new_tex,
        "structured":  structured,
    }
