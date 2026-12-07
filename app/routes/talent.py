"""Students' "ready to work" posts. Recruiters browse them to find talent."""

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.auth import get_current_user, require_student
from app.database import get_db
from app.models import TalentPost, User
from app.realtime import broadcast_authenticated_from_sync
from app.schemas import TalentPostCreate, TalentPostResponse

router = APIRouter(prefix="/talent", tags=["Talent posts"])


def load_post(post_id: int, db: Session) -> TalentPost:
    post = (
        db.query(TalentPost)
        .options(joinedload(TalentPost.student))
        .filter(TalentPost.id == post_id)
        .first()
    )
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


def get_own_post(post_id: int, student: User, db: Session) -> TalentPost:
    post = load_post(post_id, db)
    if post.student_id != student.id:
        raise HTTPException(status_code=403, detail="You can only manage your own posts")
    return post


def message(kind: str, post: TalentPost) -> dict:
    return {"type": kind, "post": TalentPostResponse.model_validate(post).model_dump(mode="json")}


@router.get("/", response_model=list[TalentPostResponse])
def list_posts(
    search: Optional[str] = Query(None, description="Matches role title or about"),
    category: Optional[str] = Query(None),
    state: Optional[str] = Query(None),
    district: Optional[str] = Query(None),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Any logged-in user can browse talent (contact details need a login)."""
    query = db.query(TalentPost).options(joinedload(TalentPost.student))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(TalentPost.title.ilike(term), TalentPost.about.ilike(term)))
    if category and category != "all":
        query = query.filter(TalentPost.category.ilike(category))
    if state:
        query = query.filter(TalentPost.state.ilike(state.strip()))
    if district:
        query = query.filter(TalentPost.district.ilike(district.strip()))
    return query.order_by(TalentPost.id.desc()).offset(skip).limit(limit).all()


@router.get("/mine", response_model=list[TalentPostResponse])
def my_posts(student: User = Depends(require_student), db: Session = Depends(get_db)):
    return (
        db.query(TalentPost)
        .options(joinedload(TalentPost.student))
        .filter(TalentPost.student_id == student.id)
        .order_by(TalentPost.id.desc())
        .all()
    )


@router.post("/", response_model=TalentPostResponse, status_code=status.HTTP_201_CREATED)
def create_post(
    data: TalentPostCreate,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    post = TalentPost(**data.model_dump(), student_id=student.id)
    db.add(post)
    db.commit()
    post = load_post(post.id, db)

    broadcast_authenticated_from_sync(message("talent_created", post))
    return post


@router.put("/{post_id}", response_model=TalentPostResponse)
def update_post(
    post_id: int,
    data: TalentPostCreate,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    post = get_own_post(post_id, student, db)
    for field, value in data.model_dump().items():
        setattr(post, field, value)
    db.commit()
    db.refresh(post)

    broadcast_authenticated_from_sync(message("talent_updated", post))
    return post


@router.delete("/{post_id}")
def delete_post(
    post_id: int,
    student: User = Depends(require_student),
    db: Session = Depends(get_db),
):
    post = get_own_post(post_id, student, db)
    db.delete(post)
    db.commit()

    broadcast_authenticated_from_sync({"type": "talent_deleted", "post_id": post_id})
    return {"message": "Post deleted", "post_id": post_id}
