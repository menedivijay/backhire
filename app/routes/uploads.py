"""Resume uploads for students. Files are saved under backhire/uploads/resumes
and served at /uploads/resumes/<random-name> (see main.py)."""

import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from app.auth import require_student
from app.config import UPLOAD_DIR
from app.models import User

router = APIRouter(prefix="/uploads", tags=["Uploads"])

UPLOAD_ROOT = UPLOAD_DIR
RESUME_DIR = UPLOAD_ROOT / "resumes"
RESUME_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED = {".pdf", ".doc", ".docx"}
MAX_BYTES = 5 * 1024 * 1024  # 5 MB


@router.post("/resume")
async def upload_resume(file: UploadFile = File(...), student: User = Depends(require_student)):
    extension = Path(file.filename or "").suffix.lower()
    if extension not in ALLOWED:
        raise HTTPException(status_code=400, detail="Upload a PDF or Word document (.pdf, .doc, .docx)")

    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Resume must be 5 MB or smaller")
    if not data:
        raise HTTPException(status_code=400, detail="The file is empty")

    # Random, unguessable file name
    name = f"{student.id}-{uuid.uuid4().hex}{extension}"
    (RESUME_DIR / name).write_bytes(data)

    return {"url": f"/uploads/resumes/{name}", "filename": file.filename, "size": len(data)}
