from typing import List, Tuple
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session
from database import get_db
from dependencies import get_current_user
from models import Profile, User
from routers.auth import serialize_user
from schemas import ProfileUpdateRequest, UserPublicResponse, UserResponse

router = APIRouter(prefix="/api/v1/users", tags=["Users & Profiles"])


def serialize_public_user(user: User) -> UserPublicResponse:
    return UserPublicResponse(
        user_id=user.user_id,
        username=user.username,
        full_name=user.profile.full_name if user.profile else None,
        institution_or_group=user.profile.institution_or_group if user.profile else None,
        avatar_url=user.profile.avatar_url if user.profile else None,
        bio=user.profile.bio if user.profile else None,
    )


@router.get("/me", response_model=UserResponse)
def get_my_profile(current: Tuple[User, dict] = Depends(get_current_user)):
    user, _ = current
    return serialize_user(user)


@router.patch("/me", response_model=UserResponse)
def update_my_profile(
    data: ProfileUpdateRequest,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user, _ = current
    if user.profile is None:
        user.profile = Profile(user_id=user.user_id)

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(user.profile, field, value)

    db.commit()
    db.refresh(user)
    return serialize_user(user)


@router.get("/search", response_model=List[UserPublicResponse])
def search_users(
    query: str = Query(..., min_length=2, description="Пошук за username, email або ім'ям"),
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pattern = f"%{query}%"
    users = (
        db.query(User)
        .outerjoin(Profile)
        .filter(
            User.is_active.is_(True),
            or_(
                User.username.ilike(pattern),
                User.email.ilike(pattern),
                Profile.full_name.ilike(pattern),
            ),
        )
        .limit(20)
        .all()
    )
    return [serialize_public_user(u) for u in users]


@router.get("/{user_id}", response_model=UserPublicResponse)
def get_user_by_id(
    user_id: UUID,
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.user_id == user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )
    return serialize_public_user(user)