from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.auth import require_recruiter, require_student
from app.database import get_db
from app.models import Application, Job, User
from app.realtime import broadcast_from_sync, send_to_users_from_sync
from app.schemas import (
    ApplicationCreate,
    ApplicationResponse,
    JobCreate,
    JobResponse,
)

router = APIRouter(prefix="/jobs", tags=["Jobs"])


# ---------- helpers ----------

def get_job_or_404(job_id: int, db: Session) -> Job:
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


def get_owned_job(job_id: int, recruiter: User, db: Session) -> Job:
    job = get_job_or_404(job_id, db)
    if job.recruiter_id != recruiter.id:
        raise HTTPException(status_code=403, detail="You can only manage jobs you posted")
    return job


def application_counts(db: Session, job_ids: list[int]) -> dict[int, int]:
    if not job_ids:
        return {}
    rows = (
        db.query(Application.job_id, func.count(Application.id))
        .filter(Application.job_id.in_(job_ids))
        .group_by(Application.job_id)
        .all()
    )
    return {job_id: count for job_id, count in rows}


def to_response(job: Job, count: int = 0) -> JobResponse:
    response = JobResponse.model_validate(job)
    response.applications_count = count
    return response


def with_counts(db: Session, jobs: list[Job]) -> list[JobResponse]:
    counts = application_counts(db, [job.id for job in jobs])
    return [to_response(job, counts.get(job.id, 0)) for job in jobs]


def job_message(kind: str, job: Job, db: Session) -> dict:
    count = application_counts(db, [job.id]).get(job.id, 0)
    return {"type": kind, "job": to_response(job, count).model_dump(mode="json")}


# ---------- public ----------

@router.get("/", response_model=list[JobResponse])
def get_all_jobs(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None, description="Matches title, company or description"),
    category: Optional[str] = Query(None, description="Category id, e.g. 'it'"),
    location: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    city: Optional[str] = Query(None),
    recruiter_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(Job)

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(Job.title.ilike(term), Job.company.ilike(term), Job.description.ilike(term))
        )
    if category and category != "all":
        query = query.filter(Job.category.ilike(category))
    if location:
        query = query.filter(Job.location.ilike(f"%{location.strip()}%"))
    if state:
        query = query.filter(Job.state.ilike(state.strip()))
    if district:
        query = query.filter(Job.district.ilike(district.strip()))
    if city:
        query = query.filter(Job.city.ilike(f"%{city.strip()}%"))
    if recruiter_id:
        query = query.filter(Job.recruiter_id == recruiter_id)

    jobs = query.order_by(Job.id.desc()).offset(skip).limit(limit).all()
    return with_counts(db, jobs)


# ---------- recruiter ----------

@router.get("/mine", response_model=list[JobResponse])
def get_my_jobs(recruiter: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    jobs = db.query(Job).filter(Job.recruiter_id == recruiter.id).order_by(Job.id.desc()).all()
    return with_counts(db, jobs)


@router.post("/", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
def create_job(
    job_data: JobCreate,
    recruiter: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    new_job = Job(**job_data.model_dump(), recruiter_id=recruiter.id)
    db.add(new_job)
    db.commit()
    db.refresh(new_job)

    broadcast_from_sync(job_message("job_created", new_job, db))
    return to_response(new_job)


@router.put("/{job_id}", response_model=JobResponse)
def update_job(
    job_id: int,
    job_data: JobCreate,
    recruiter: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    job = get_owned_job(job_id, recruiter, db)
    for field, value in job_data.model_dump().items():
        setattr(job, field, value)
    db.commit()
    db.refresh(job)

    message = job_message("job_updated", job, db)
    broadcast_from_sync(message)
    return message["job"]


@router.delete("/{job_id}")
def delete_job(
    job_id: int,
    recruiter: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    job = get_owned_job(job_id, recruiter, db)
    db.delete(job)
    db.commit()

    broadcast_from_sync({"type": "job_deleted", "job_id": job_id})
    return {"message": "Job deleted successfully", "job_id": job_id}


@router.get("/{job_id}/applications", response_model=list[ApplicationResponse])
def get_job_applications(
    job_id: int,
    recruiter: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    get_owned_job(job_id, recruiter, db)
    return (
        db.query(Application)
        .options(joinedload(Application.student), joinedload(Application.job))
        .filter(Application.job_id == job_id)
        .order_by(Application.id.desc())
        .all()
    )


# ---------- student ----------

@router.post(
    "/{job_id}/apply",
    response_model=ApplicationResponse,
    status_code=status.HTTP_201_CREATED,
)
def apply_to_job(
    job_id: int,
    data: ApplicationCreate,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    job = get_job_or_404(job_id, db)

    application = Application(
        job_id=job.id,
        student_id=student.id,
        cover_letter=(data.cover_letter or "").strip() or None,
        status="applied",
    )
    db.add(application)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="You have already applied to this job")
    db.refresh(application)

    payload = ApplicationResponse.model_validate(application).model_dump(mode="json")
    send_to_users_from_sync(
        {job.recruiter_id, student.id}, {"type": "application_created", "application": payload}
    )
    # Applicant counts are public, so refresh the job card for everyone
    broadcast_from_sync(job_message("job_updated", job, db))
    return application


# Must stay last so "/mine" isn't treated as an id
@router.get("/{job_id}", response_model=JobResponse)
def get_job_by_id(job_id: int, db: Session = Depends(get_db)):
    job = get_job_or_404(job_id, db)
    return to_response(job, application_counts(db, [job.id]).get(job.id, 0))
