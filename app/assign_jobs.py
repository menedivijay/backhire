"""Give jobs that have no owner (e.g. the old sample jobs) to a recruiter.

Run from the backhire folder:
    python -m app.assign_jobs recruiter@email.com
That recruiter can then edit/delete those jobs and see their applicants.
"""

import sys

import app.main  # noqa: F401  (creates tables / new columns)
from app.database import SessionLocal
from app.models import ROLE_RECRUITER, Job, User


def assign(email: str) -> None:
    db = SessionLocal()
    try:
        recruiter = db.query(User).filter(User.email == email.strip().lower()).first()
        if not recruiter or recruiter.role != ROLE_RECRUITER:
            print(f"No recruiter account found for {email}")
            return

        jobs = db.query(Job).filter(Job.recruiter_id.is_(None)).all()
        for job in jobs:
            job.recruiter_id = recruiter.id
        db.commit()
        print(f"Assigned {len(jobs)} unowned job(s) to {recruiter.name} ({recruiter.email}).")
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m app.assign_jobs recruiter@email.com")
        sys.exit(1)
    assign(sys.argv[1])
