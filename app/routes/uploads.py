"""Resume uploads for students. Files are saved in the database (resume_files
table) and served at /uploads/resumes/<random-name>. Older resumes saved on
disk under UPLOAD_DIR/resumes are still served from there."""

import re
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.auth import require_student
from app.config import UPLOAD_DIR
from app.database import get_db
from app.models import ResumeFile, User

router = APIRouter(prefix="/uploads", tags=["Uploads"])

RESUME_DIR = UPLOAD_DIR / "resumes"

CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".doc": "application/msword",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
SAFE_NAME = re.compile(r"^[A-Za-z0-9-]+\.(pdf|doc|docx)$")


@router.post("/resume")
def upload_resume(
    file: UploadFile = File(...),
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    extension = Path(file.filename or "").suffix.lower()
    if extension not in CONTENT_TYPES:
        raise HTTPException(status_code=400, detail="Upload a PDF or Word document (.pdf, .doc, .docx)")

    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(status_code=413, detail="Resume must be 5 MB or smaller")
    if not data:
        raise HTTPException(status_code=400, detail="The file is empty")

    # Random, unguessable file name
    name = f"{student.id}-{uuid.uuid4().hex}{extension}"
    db.add(ResumeFile(name=name, content=data, content_type=CONTENT_TYPES[extension]))
    db.commit()

    return {"url": f"/uploads/resumes/{name}", "filename": file.filename, "size": len(data)}


@router.get("/resumes/{name}")
def get_resume(name: str, db: Session = Depends(get_db)):
    if not SAFE_NAME.match(name):
        raise HTTPException(status_code=404, detail="Not Found")

    resume = db.get(ResumeFile, name)
    if resume:
        return Response(
            content=resume.content,
            media_type=resume.content_type,
            headers={"Cache-Control": "private, max-age=86400"},
        )

    # Resumes uploaded before they were stored in the database
    path = RESUME_DIR / name
    if path.is_file():
        return FileResponse(path)

    raise HTTPException(status_code=404, detail="Not Found")
