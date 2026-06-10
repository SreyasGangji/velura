from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import Response
from routers.generate import job_store

router = APIRouter()

@router.get("")
async def list_jobs(limit: int = Query(None, gt=0)):
    all_jobs = [
        {
            "id":                       j["job_id"],
            "company":                  j["company"],
            "title":                    j["job_title"],
            "date":                     j["date"],
            "ats_score":                j["ats_score"],
            "status":                   j["status"],
            "keywords_required":        j.get("keywords_required", []),
            "keywords_nice_to_have":    j.get("keywords_nice_to_have", []),
        }
        for j in sorted(job_store.values(), key=lambda x: x["date"], reverse=True)
    ]

    if limit is not None:
        return {"jobs": all_jobs[:limit]}
    return {"jobs": all_jobs}


@router.get("/{job_id}")
async def get_job(job_id: str):
    job = job_store.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    has_cl_pdf = job.get("coverletter_pdf") is not None
    return {
        "job_id":                job["job_id"],
        "company":               job["company"],
        "job_title":             job["job_title"],
        "resume_tex":            job["resume_tex"],
        "coverletter_tex":       job["coverletter_tex"],
        "resume_pdf_url":        f"/api/jobs/{job_id}/pdf/resume",
        "coverletter_pdf_url":   f"/api/jobs/{job_id}/pdf/coverletter" if has_cl_pdf else None,
        "ats":                   job["ats"],
        "keywords_required":     job.get("keywords_required", []),
        "keywords_nice_to_have": job.get("keywords_nice_to_have", []),
        "cl_warning":            job.get("cl_warning"),
        "archetype":             job.get("tailored_json", {}).get("archetype"),
        "tailored_json":         job.get("tailored_json"),
        "job_fit":               job.get("job_fit"),
        "evaluation":            job.get("evaluation"),
    }


@router.get("/{job_id}/pdf/{doc_type}")
async def get_pdf(job_id: str, doc_type: str):
    job = job_store.get(job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    if doc_type == "resume":
        return Response(content=job["resume_pdf"], media_type="application/pdf")
    elif doc_type == "coverletter":
        if job.get("coverletter_pdf") is None:
            raise HTTPException(503, "Cover letter PDF unavailable — please recompile from the review screen.")
        return Response(content=job["coverletter_pdf"], media_type="application/pdf")
    raise HTTPException(400, "Invalid doc type")
