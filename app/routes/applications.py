from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.auth import require_recruiter, require_student
from app.database import get_db
from app.models import Application, User
from app.realtime import send_to_users_from_sync
from app.routes.jobs import job_message
from app.realtime import broadcast_from_sync
from app.schemas import ApplicationResponse, ApplicationStatusUpdate

router = APIRouter(prefix="/applications", tags=["Applications"])


def load_application(application_id: int, db: Session) -> Application:
    application = (
        db.query(Application)
        .options(joinedload(Application.job), joinedload(Application.student))
        .filter(Application.id == application_id)
        .first()
    )
    if not application:
        raise HTTPException(status_code=404, detail="Application not found")
    return application


@router.get("/me", response_model=list[ApplicationResponse])
def my_applications(student: User = Depends(require_student), db: Session = Depends(get_db)):
    """Everything the logged-in student has applied to."""
    return (
        db.query(Application)
        .options(joinedload(Application.job))
        .filter(Application.student_id == student.id)
        .order_by(Application.id.desc())
        .all()
    )


@router.patch("/{application_id}/status", response_model=ApplicationResponse)
def update_status(
    application_id: int,
    data: ApplicationStatusUpdate,
    recruiter: User = Depends(require_recruiter),
    db: Session = Depends(get_db),
):
    """Recruiter moves an applicant to reviewed / shortlisted / rejected / hired."""
    application = load_application(application_id, db)
    if application.job.recruiter_id != recruiter.id:
        raise HTTPException(status_code=403, detail="This applicant is not for one of your jobs")

    application.status = data.status
    db.commit()
    db.refresh(application)

    payload = ApplicationResponse.model_validate(application).model_dump(mode="json")
    send_to_users_from_sync(
        {recruiter.id, application.student_id},
        {"type": "application_updated", "application": payload},
    )
    return application


@router.delete("/{application_id}")
def withdraw(
    application_id: int,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    """Student withdraws their application."""
    application = load_application(application_id, db)
    if application.student_id != student.id:
        raise HTTPException(status_code=403, detail="You can only withdraw your own applications")

    job = application.job
    db.delete(application)
    db.commit()

    send_to_users_from_sync(
        {job.recruiter_id, student.id},
        {"type": "application_deleted", "application_id": application_id, "job_id": job.id},
    )
    broadcast_from_sync(job_message("job_updated", job, db))
    return {"message": "Application withdrawn", "application_id": application_id}
