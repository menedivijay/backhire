from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import relationship

from app.database import Base

ROLE_STUDENT = "student"
ROLE_RECRUITER = "recruiter"

APPLICATION_STATUSES = ("applied", "reviewed", "shortlisted", "rejected", "hired")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    email = Column(String(255), nullable=False, unique=True, index=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, index=True)  # "student" | "recruiter"

    phone = Column(String(30))
    location = Column(String(150))
    headline = Column(String(200))  # student: "Final-year CS student" / recruiter: job title
    company = Column(String(150))  # recruiters only
    state = Column(String(80))
    district = Column(String(80))
    city = Column(String(80))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    jobs = relationship("Job", back_populates="recruiter")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(150), nullable=False)
    company = Column(String(150), nullable=False)
    location = Column(String(150), nullable=False)
    salary = Column(String(100))
    description = Column(Text)
    category = Column(String(100), index=True)  # job role id, e.g. "mobile", "ac", "cctv"
    state = Column(String(80), index=True)
    district = Column(String(80), index=True)
    city = Column(String(80))

    experience = Column(String(100))
    employment_type = Column(String(50))
    skills = Column(JSON, default=list)
    responsibilities = Column(JSON, default=list)
    requirements = Column(JSON, default=list)
    benefits = Column(JSON, default=list)
    about_company = Column(Text)
    vacancies = Column(Integer)
    logo_color = Column(String(20))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    # Recruiter who posted the job (NULL for the old sample jobs)
    recruiter_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), index=True)
    recruiter = relationship("User", back_populates="jobs")

    applications = relationship(
        "Application", back_populates="job", cascade="all, delete-orphan", passive_deletes=True
    )


class Application(Base):
    """A student applying to a job."""

    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("job_id", "student_id", name="uq_application_job_student"),)

    id = Column(Integer, primary_key=True, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False, index=True)
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    cover_letter = Column(Text)
    status = Column(String(20), nullable=False, default="applied")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    job = relationship("Job", back_populates="applications")
    student = relationship("User")


class TalentPost(Base):
    """A student's "ready to work" post that recruiters can browse."""

    __tablename__ = "talent_posts"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(150), nullable=False)  # desired role, e.g. "Junior React Developer"
    about = Column(Text)
    skills = Column(JSON, default=list)
    location = Column(String(150))
    category = Column(String(100))
    employment_type = Column(String(50))
    experience = Column(String(100))
    availability = Column(String(50))  # "Immediately", "In 2 weeks", ...
    expected_salary = Column(String(100))
    portfolio_url = Column(String(300))
    state = Column(String(80), index=True)
    district = Column(String(80), index=True)
    city = Column(String(80))
    phone = Column(String(30))
    email = Column(String(255))
    resume_url = Column(String(300))  # e.g. /uploads/resumes/<random>.pdf
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    student = relationship("User")


class ResumeFile(Base):
    """Uploaded resume stored in the database, so it survives server restarts
    on hosts without a permanent disk (e.g. Render's free plan)."""

    __tablename__ = "resume_files"

    name = Column(String(120), primary_key=True)  # e.g. 12-ab34....pdf
    content = Column(LargeBinary, nullable=False)
    content_type = Column(String(100), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
