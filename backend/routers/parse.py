from fastapi import APIRouter
from pydantic import BaseModel
from services.skills_db import fuzzy_extract_skills

router = APIRouter()


class ParseRequest(BaseModel):
    jd: str
    company: str
    jobTitle: str


@router.post("")
async def parse(req: ParseRequest):
    """Extract skills from JD using local taxonomy — zero AI tokens."""
    return fuzzy_extract_skills(req.jd)
