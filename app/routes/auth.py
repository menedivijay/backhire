from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.auth import create_access_token, get_current_user, hash_password, verify_password
from app.database import get_db
from app.models import ROLE_RECRUITER, User
from app.ratelimit import limit_auth
from app.schemas import (
    PasswordChange,
    TokenResponse,
    UserLogin,
    UserPublic,
    UserRegister,
    UserUpdate,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth)],
)
def register(data: UserRegister, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == data.email).first():
        raise HTTPException(status_code=409, detail="An account with this email already exists")

    if data.role == ROLE_RECRUITER and not (data.company or "").strip():
        raise HTTPException(status_code=422, detail="Recruiters must enter a company name")

    user = User(
        name=data.name.strip(),
        email=data.email,
        password_hash=hash_password(data.password),
        role=data.role,
        phone=data.phone,
        location=data.location,
        headline=data.headline,
        company=(data.company or "").strip() or None,
        state=data.state,
        district=data.district,
        city=data.city,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return TokenResponse(access_token=create_access_token(user), user=UserPublic.model_validate(user))


@router.post("/login", response_model=TokenResponse, dependencies=[Depends(limit_auth)])
def login(data: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect email or password")

    if data.role and data.role != user.role:
        label = "a Student" if user.role == "student" else "a Recruiter"
        raise HTTPException(
            status_code=403,
            detail=f"This account is registered as {label}. Switch the role above and try again.",
        )

    return TokenResponse(access_token=create_access_token(user), user=UserPublic.model_validate(user))


@router.get("/me", response_model=UserPublic)
def me(user: User = Depends(get_current_user)):
    return user


@router.put("/me", response_model=UserPublic)
def update_me(data: UserUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    for field, value in data.model_dump().items():
        setattr(user, field, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(user)
    return user


@router.post("/change-password")
def change_password(
    data: PasswordChange,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(data.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="Your current password is incorrect")
    user.password_hash = hash_password(data.new_password)
    db.commit()
    return {"message": "Password updated"}
