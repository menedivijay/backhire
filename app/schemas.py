import re
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

Role = Literal["student", "recruiter"]
ApplicationStatus = Literal["applied", "reviewed", "shortlisted", "rejected", "hired"]


def none_to_list(value):
    """Database rows created before a list column existed hold NULL; treat it as []."""
    return [] if value is None else value


# ---------- Users / auth ----------

class UserBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    phone: Optional[str] = Field(None, max_length=30)
    location: Optional[str] = Field(None, max_length=150)
    headline: Optional[str] = Field(None, max_length=200)
    company: Optional[str] = Field(None, max_length=150)
    state: Optional[str] = Field(None, max_length=80)
    district: Optional[str] = Field(None, max_length=80)
    city: Optional[str] = Field(None, max_length=80)


class UserRegister(UserBase):
    email: str
    password: str = Field(min_length=6, max_length=128)
    role: Role

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not EMAIL_RE.match(value):
            raise ValueError("Enter a valid email address")
        return value


class UserLogin(BaseModel):
    email: str
    password: str
    # The role picked on the login screen; must match the account's role
    role: Optional[Role] = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class UserUpdate(UserBase):
    pass


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=6, max_length=128)


class UserPublic(BaseModel):
    id: int
    name: str
    email: str
    role: Role
    phone: Optional[str] = None
    location: Optional[str] = None
    headline: Optional[str] = None
    company: Optional[str] = None
    state: Optional[str] = None
    district: Optional[str] = None
    city: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserPublic


# ---------- Jobs ----------

class JobCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    company: str = Field(min_length=1, max_length=150)
    location: str = Field(min_length=1, max_length=150)
    salary: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None  # job role id
    state: Optional[str] = Field(None, max_length=80)
    district: Optional[str] = Field(None, max_length=80)
    city: Optional[str] = Field(None, max_length=80)

    experience: Optional[str] = None
    employment_type: Optional[str] = None
    skills: list[str] = Field(default_factory=list)
    responsibilities: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    benefits: list[str] = Field(default_factory=list)
    about_company: Optional[str] = None
    vacancies: Optional[int] = Field(None, ge=0)
    logo_color: Optional[str] = None

    _lists_not_null = field_validator(
        "skills", "responsibilities", "requirements", "benefits", mode="before"
    )(none_to_list)


class JobResponse(JobCreate):
    id: int
    created_at: Optional[datetime] = None
    recruiter_id: Optional[int] = None
    applications_count: int = 0

    model_config = ConfigDict(from_attributes=True)


# ---------- Applications ----------

class ApplicationCreate(BaseModel):
    cover_letter: Optional[str] = Field(None, max_length=3000)


class ApplicationStatusUpdate(BaseModel):
    status: ApplicationStatus


class ApplicantInfo(BaseModel):
    id: int
    name: str
    email: str
    phone: Optional[str] = None
    location: Optional[str] = None
    headline: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ApplicationJobInfo(BaseModel):
    id: int
    title: str
    company: str
    location: str
    salary: Optional[str] = None
    logo_color: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class ApplicationResponse(BaseModel):
    id: int
    job_id: int
    student_id: int
    cover_letter: Optional[str] = None
    status: ApplicationStatus
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    job: Optional[ApplicationJobInfo] = None
    student: Optional[ApplicantInfo] = None

    model_config = ConfigDict(from_attributes=True)


# ---------- Talent ("ready to work") posts ----------

class TalentPostCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    about: Optional[str] = Field(None, max_length=3000)
    skills: list[str] = Field(default_factory=list)
    location: Optional[str] = Field(None, max_length=150)
    category: Optional[str] = None
    employment_type: Optional[str] = None
    experience: Optional[str] = None
    availability: Optional[str] = None
    expected_salary: Optional[str] = None
    portfolio_url: Optional[str] = Field(None, max_length=300)
    state: Optional[str] = Field(None, max_length=80)
    district: Optional[str] = Field(None, max_length=80)
    city: Optional[str] = Field(None, max_length=80)
    phone: Optional[str] = Field(None, max_length=30)
    email: Optional[str] = Field(None, max_length=255)
    resume_url: Optional[str] = Field(None, max_length=300)

    _skills_not_null = field_validator("skills", mode="before")(none_to_list)


class TalentPostResponse(TalentPostCreate):
    id: int
    student_id: int
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None
    student: Optional[ApplicantInfo] = None

    model_config = ConfigDict(from_attributes=True)
