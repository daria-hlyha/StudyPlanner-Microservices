import uuid
from datetime import datetime, timezone
from typing import Tuple
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session
from database import get_db
from dependencies import get_current_user
from models import Profile, RevokedToken, Role, User
from rabbitmq import publish_event
from schemas import (
    TokenResponse,
    TokenVerifyResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from security import (
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


def serialize_user(user: User) -> UserResponse:
    return UserResponse(
        user_id=user.user_id,
        username=user.username,
        email=user.email,
        is_active=user.is_active,
        created_at=user.created_at,
        profile=user.profile,
        roles=[role.name for role in user.roles],
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register_user(data: UserRegisterRequest, db: Session = Depends(get_db)):
    existing_user = (
        db.query(User)
        .filter(or_(User.username == data.username, User.email == data.email))
        .first()
    )
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User with this username or email already exists",
        )

    owner_role = db.query(Role).filter(Role.name == "owner").first()

    new_user = User(
        username=data.username,
        email=data.email,
        password_hash=hash_password(data.password),
    )
    new_user.profile = Profile(
        full_name=data.full_name,
        institution_or_group=data.institution_or_group,
    )
    if owner_role:
        new_user.roles.append(owner_role)

    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    publish_event(
        event_type="auth.user.registered",
        data={
            "user_id": str(new_user.user_id),
            "username": new_user.username,
            "email": new_user.email,
            "roles": [role.name for role in new_user.roles],
        },
    )

    return serialize_user(new_user)


@router.post("/login", response_model=TokenResponse)
def login_user(data: UserLoginRequest, db: Session = Depends(get_db)):
    user = (
        db.query(User)
        .filter(or_(User.username == data.login, User.email == data.login))
        .first()
    )
    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    access_token, _, _ = create_access_token(user.user_id)
    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout", status_code=status.HTTP_200_OK)
def logout_user(
    current: Tuple[User, dict] = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _, payload = current
    jti = uuid.UUID(payload["jti"])
    expires_at = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)

    if not db.query(RevokedToken).filter(RevokedToken.jti == jti).first():
        db.add(RevokedToken(jti=jti, expires_at=expires_at))
        db.commit()

    return {"message": "Successfully logged out"}


@router.get("/verify", response_model=TokenVerifyResponse)
def verify_token(current: Tuple[User, dict] = Depends(get_current_user)):
    user, payload = current
    return TokenVerifyResponse(
        valid=True,
        user_id=user.user_id,
        jti=uuid.UUID(payload["jti"]),
        roles=[role.name for role in user.roles],
    )