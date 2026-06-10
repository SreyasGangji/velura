from fastapi import APIRouter, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse
import os, io
from datetime import datetime
from pathlib import Path

from services.ai_service import convert_resume_to_latex

router = APIRouter()

UPLOAD_DIR = Path("./uploaded_resumes")
ASSETS_DIR = Path("./assets")
ALLOWED_EXTENSIONS = {".tex", ".pdf", ".docx"}

UPLOAD_DIR.mkdir(exist_ok=True)
ASSETS_DIR.mkdir(exist_ok=True)

# In-memory file history (swap for DB in production)
file_store: dict = {}


def _extract_pdf_text(content: bytes) -> str:
    from pdfminer.high_level import extract_text
    return extract_text(io.BytesIO(content))


def _extract_docx_text(content: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(content))
    lines = [p.text for p in doc.paragraphs if p.text.strip()]
    # Also pull text from tables (common in DOCX resume layouts)
    for table in doc.tables:
        for row in table.rows:
            for cell in row.cells:
                if cell.text.strip() and cell.text not in lines:
                    lines.append(cell.text.strip())
    return "\n".join(lines)


@router.get("")
async def list_resumes():
    files = [
        {
            "id": fid,
            "name": info["name"],
            "type": info["type"],
            "uploadedAt": info["uploadedAt"],
            "size": info["size"],
            "converted": info.get("converted", False),
        }
        for fid, info in file_store.items()
    ]
    files.sort(key=lambda x: x["uploadedAt"], reverse=True)
    return {"files": files}


@router.post("/upload")
async def upload_resume(file: UploadFile = File(...)):
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Only .tex, .pdf, and .docx files are allowed")

    contents = await file.read()
    if len(contents) > 5 * 1024 * 1024:
        raise HTTPException(400, "File size too large (max 5MB)")

    filename_lower = file.filename.lower()
    if "cover" in filename_lower or "letter" in filename_lower:
        file_type = "cover_letter"
        assets_filename = "base_coverletter.tex"
    else:
        file_type = "resume"
        assets_filename = "base_resume.tex"

    converted = False

    if ext == ".tex":
        tex_content = contents.decode("utf-8")
    elif ext == ".pdf":
        try:
            plain_text = _extract_pdf_text(contents)
        except Exception as e:
            raise HTTPException(422, f"Could not extract text from PDF: {e}")
        try:
            tex_content = convert_resume_to_latex(plain_text)
        except Exception as e:
            raise HTTPException(502, f"AI conversion failed: {e}")
        converted = True
    else:  # .docx
        try:
            plain_text = _extract_docx_text(contents)
        except Exception as e:
            raise HTTPException(422, f"Could not extract text from DOCX: {e}")
        try:
            tex_content = convert_resume_to_latex(plain_text)
        except Exception as e:
            raise HTTPException(502, f"AI conversion failed: {e}")
        converted = True

    # Write to assets so the generate pipeline uses it immediately
    (ASSETS_DIR / assets_filename).write_text(tex_content, encoding="utf-8")

    # Keep a copy in upload history
    file_id = f"{file_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{hash(file.filename) % 10000}"
    upload_path = UPLOAD_DIR / f"{file_id}.tex"
    upload_path.write_text(tex_content, encoding="utf-8")

    file_info = {
        "id": file_id,
        "name": file.filename,
        "type": file_type,
        "uploadedAt": datetime.now().isoformat(),
        "size": len(contents),
        "path": str(upload_path),
        "converted": converted,
    }
    file_store[file_id] = file_info

    return JSONResponse(content={
        "file": {
            "id": file_info["id"],
            "name": file_info["name"],
            "type": file_info["type"],
            "uploadedAt": file_info["uploadedAt"],
            "size": file_info["size"],
            "converted": converted,
        }
    })


@router.get("/{file_id}")
async def get_resume(file_id: str):
    info = file_store.get(file_id)
    if not info:
        raise HTTPException(404, "File not found")
    return {
        "id": info["id"],
        "name": info["name"],
        "type": info["type"],
        "uploadedAt": info["uploadedAt"],
        "size": info["size"],
        "converted": info.get("converted", False),
        "content": "",
    }


@router.delete("/{file_id}")
async def delete_resume(file_id: str):
    info = file_store.get(file_id)
    if not info:
        raise HTTPException(404, "File not found")
    try:
        path = Path(info["path"])
        if path.exists():
            path.unlink()
    except Exception as e:
        print(f"Warning: could not delete {info['path']}: {e}")
    del file_store[file_id]
    return {"message": "File deleted successfully"}
