from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import jobs, parse, generate, recompile, resumes, onboarding
import os

app = FastAPI(title="Velura API", version="1.0.0")

_allowed_origins = [o.strip() for o in os.getenv(
    "CORS_ORIGINS",
    f"{os.getenv('NEXT_PUBLIC_APP_URL', 'http://localhost:3000')},http://localhost:3000"
).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Requested-With"],
)

app.include_router(jobs.router,       prefix="/api/jobs",      tags=["jobs"])
app.include_router(parse.router,      prefix="/api/parse-jd",  tags=["parse"])
app.include_router(generate.router,   prefix="/api/generate",  tags=["generate"])
app.include_router(recompile.router,  prefix="/api/recompile", tags=["recompile"])
app.include_router(resumes.router,        prefix="/api/resumes",    tags=["resumes"])
app.include_router(onboarding.router,     prefix="/api/onboarding", tags=["onboarding"])

@app.get("/health")
def health():
    return {"status": "ok", "service": "velura-backend"}
